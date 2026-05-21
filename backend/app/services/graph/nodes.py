import json
import re
from pydantic import SecretStr
import os
from typing import List, Dict, Any
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from dotenv import load_dotenv
import logging

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from .state import PaperAnalysisState

# Creates a ChatGroq LLM instance
def get_llm(temperature: float = 0.1) -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("GROQ_API_KEY is not set")

    return ChatGroq(
        model="llama-3.3-70b-versatile",
        temperature=temperature,
        api_key=SecretStr(api_key),
        max_tokens=4096,
    )
    
CHUNK_SIZE = 80    # lines per chunk
OVERLAP    = 10    # overlap between chunks

from typing import Union

# Convert LLM content safely into string

def normalize_llm_content(content: Union[str, list[Any]]) -> str:
    # If already string
    if isinstance(content, str):
        return content

    # Convert list into string
    return "\n".join(
        item if isinstance(item, str) else json.dumps(item)
        for item in content
    )


# Convert PDF lines into tagged text
# Example:
# [P1 L5] Some text
 
def lines_to_tagged_text(lines: List[Dict]) -> str:
    parts = []
    for line in lines:
        tag  = f"[P{line['page']} L{line['line_on_page']}]"
        parts.append(f"{tag} {line['text']}")
    return "\n".join(parts)
    
# Splits lines list into overlapping chunks 
   
def split_lines_into_chunks(lines: List[Dict]) -> List[List[Dict]]:
    chunks = []
    start  = 0
    total  = len(lines)
    while start < total:
        end = min(start + CHUNK_SIZE, total)
        chunks.append(lines[start:end])
        start += CHUNK_SIZE - OVERLAP
    return chunks
    
# Handles: clean JSON, JSON with surrounding text, markdown code blocks
# Returns empty list if all parsing fails   
def safe_parse_json_list(raw: str) -> List[Dict]:
    text = raw.strip()
    
    # Attempt 1: direct parse
    try:
        result = json.loads(text)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass
    
    # Attempt 2: extract [...] with regex
    try:
        match = re.search(r'\[.*\]', text, re.DOTALL)
        if match:
            result = json.loads(match.group(0))
            if isinstance(result, list):
                return result
    except (json.JSONDecodeError, AttributeError):
        pass
    
    # Attempt 3: strip markdown code fences
    try:
        if "```" in text:
            for part in text.split("```"):
                part = part.strip().lstrip("json").strip()
                try:
                    result = json.loads(part)
                    if isinstance(result, list):
                        return result
                except json.JSONDecodeError:
                    continue
    except Exception:
        pass
    
    logger.warning(f"Could not parse JSON list from: {text[:200]}")
    return []

# Safely parse JSON dictionary

def safe_parse_json_dict(raw: str) -> Dict:
    text = raw.strip()
    
    try:
        result = json.loads(text)
        if isinstance(result, dict):
            return result
    except json.JSONDecodeError:
        pass

    try:
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            result = json.loads(match.group(0))
            if isinstance(result, dict):
                return result
    except (json.JSONDecodeError, AttributeError):
        pass

    try:
        if "```" in text:
            for part in text.split("```"):
                part = part.strip().lstrip("json").strip()
                try:
                    result = json.loads(part)
                    if isinstance(result, dict):
                        return result
                except json.JSONDecodeError:
                    continue
    except Exception:
        pass

    logger.warning(f"Could not parse JSON dict from: {text[:200]}")
    return {}

CLAIM_EXTRACTOR_SYSTEM = """You are a specialized research paper claim extractor.
Your ONLY job is to find explicit claims made by the paper's authors.

A CLAIM is a direct assertion by the authors:
- Performance: "Our method achieves 94.2% accuracy"
- Novelty: "We are the first to..."  
- Comparison: "We outperform previous methods by 15%"
- Methodology: "We propose a new architecture that..."

NOT a claim: background information, citations from other papers, future work suggestions.

RULES:
1. Return ONLY a valid JSON array. No explanation. No markdown.
2. Include ONLY claims actually present in the provided text.
3. Use the [P# L#] tags in the text to find page and line numbers.
4. Empty array [] is valid if no claims are found in this section."""


# NODE 1 → Extract Claims
# INPUT  → lines
# OUTPUT → claims

def claim_extractor_node(state: PaperAnalysisState) -> Dict[str, Any]:

    logger.info("NODE 1: Claim Extractor starting")

    lines = state["lines"]

    # Format paper to tagged text
    paper_text = lines_to_tagged_text(lines)

    # Split into chunks
    chunks = split_lines_into_chunks(lines)

    logger.info(f"Claim extractor: {len(lines)} lines → {len(chunks)} chunks")

    llm = get_llm(temperature=0.1)

    all_claims = []

    # Process each chunk

    for i, chunk in enumerate(chunks):

        chunk_text = lines_to_tagged_text(chunk)

        user_prompt = f"""Extract all claims from this research paper section.
Only extract claims that appear IN THIS TEXT - do not invent claims.

TEXT:
{chunk_text}

Return a JSON array. Each element must have:
{{
  "claim_text": "brief summary of the claim",
  "type": "performance" | "novelty" | "comparison" | "methodology",
  "page": <integer>,
  "line": <integer>,
  "evidence_quote": "exact words from the paper",
  "trust_score": <integer 1-10>,
  "trust_reason": "why this trust score"
}}

Trust score guide:
10 = rigorous experiments with statistical tests
8-9 = clear experiments with metrics
6-7 = experiments but metrics are vague
4-5 = weak or indirect evidence
1-3 = speculation or no evidence

Return ONLY the JSON array."""

        try:

            response = llm.invoke([
                SystemMessage(content=CLAIM_EXTRACTOR_SYSTEM),
                HumanMessage(content=user_prompt)
            ])

            # Convert AIMessage content safely to string
            content = response.content

            # Convert list → string if needed
            if isinstance(content, list):
                content = "\n".join(
                    item if isinstance(item, str)
                    else json.dumps(item)
                    for item in content
                )
            # Parse JSON safely
            parsed_claims = safe_parse_json_list(content)

            logger.info(
                f"Chunk {i+1}/{len(chunks)} → "
                f"{len(parsed_claims)} claims extracted"
            )

            all_claims.extend(parsed_claims)

        except Exception as e:
            logger.error(f"Chunk {i+1} failed: {e}")
            continue

    # VALIDATE CLAIMS

    valid_claims = []

    valid_types = {
        "performance",
        "novelty",
        "comparison",
        "methodology"
    }

    for claim in all_claims:

        # Required fields
        required_fields = [
            "claim_text",
            "type",
            "page",
            "line"
        ]

        # Skip invalid claim
        if not all(k in claim for k in required_fields):
            continue

        # Normalize invalid type
        if claim.get("type") not in valid_types:
            claim["type"] = "methodology"

        # Validate numbers
        try:
            claim["page"] = int(claim["page"])
            claim["line"] = int(claim["line"])

            trust_score = int(claim.get("trust_score", 5))
            claim["trust_score"] = max(1, min(10, trust_score))

        except (ValueError, TypeError):
            continue

        valid_claims.append(claim)

    # Remove duplicate claims

    seen = set()
    unique = []

    for claim in valid_claims:

        # Create normalized key
        key = re.sub(
            r"[^a-z0-9]",
            "",
            claim["claim_text"].lower()
        )[:80]

        # Add unique only
        if key and key not in seen:
            seen.add(key)
            unique.append(claim)

    logger.info(
        f"Claim extractor done: {len(unique)} unique claims"
    )

    return {
        "claims": unique,
        "paper_text": paper_text,
        "total_claims_found": len(unique),
        "current_step":
            f"Found {len(unique)} claims. Now verifying evidence..."
    }
    
    
# NODE 2 → Find Evidence
    
def evidence_finder_node(state: PaperAnalysisState, claim: Dict[str, Any]) -> Dict[str, Any]:

    # Get claim text
    claim_text = claim.get("claim_text", "unknown claim")
    logger.info(f"Evidence finder: checking '{claim_text[:50]}...'")

    # Get paper text
    paper_text = state.get("paper_text", "")
    
    # If no paper text
    if not paper_text:
        logger.warning(f"Evidence finder: no paper_text available for claim '{claim_text[:30]}'")
        return {
            "claims_with_evidence": [{
                **claim,
                "evidence_found": False,
                "verification_status": "unverified",
                "verification_notes": "Paper text not available for verification",
            }]
        }

    user_prompt = f"""I need you to find evidence for this specific claim:

CLAIM: "{claim_text}"
CLAIM TYPE: {claim.get('type', 'unknown')}
CLAIMED LOCATION: Page {claim.get('page')}, Line {claim.get('line')}

FULL PAPER TEXT:
{paper_text}

Search the paper and return JSON with this EXACT structure:
{{
  "evidence_found": true or false,
  "evidence_quote": "exact text from paper that supports or contradicts",
  "evidence_location": "Page X, Line Y",
  "verification_status": "verified" | "partially_verified" | "unverified" | "contradicted",
  "verification_notes": "explanation of what you found",
  "adjusted_trust_score": <integer 1-10>
}}

verification_status guide:
- "verified":           claim has clear supporting evidence in the paper
- "partially_verified": some evidence exists but it is incomplete or conditional
- "unverified":         claim is stated but no supporting evidence found
- "contradicted":       paper elsewhere says something contradicting the claim

Return ONLY the JSON object."""

    EVIDENCE_FINDER_SYSTEM = """You are a research paper evidence verification specialist.
You receive ONE specific claim and the full paper text.
Your job is to find whether the paper actually provides evidence for this claim.

WHAT TO LOOK FOR:
- Experimental results that support the claim
- Tables, figures, or benchmarks cited
- Specific numbers, percentages, or metrics
- Conditions or limitations on the claim

BE HONEST: if the evidence is weak or the claim is overstated, say so.

RULES:
1. Return ONLY valid JSON. No explanation. No markdown.
2. Search the FULL paper text provided, not just the area near the claim."""

    llm = get_llm(temperature=0.1)
    

    try:
        response = llm.invoke([
            SystemMessage(content=EVIDENCE_FINDER_SYSTEM),
            HumanMessage(content=user_prompt)
        ])
        
        content = normalize_llm_content(response.content)
        evidence_data = safe_parse_json_dict(content)
        
        if isinstance(content, list):
            content = "\n".join(
                item if isinstance(item, str) else json.dumps(item)
                for item in content
            )

        evidence_data = safe_parse_json_dict(content)
        
        # Merge claim + evidence
        enriched_claim = {
            **claim,
            **evidence_data,
        }

        if "adjusted_trust_score" in enriched_claim:
            try:
                enriched_claim["adjusted_trust_score"] = int(
                    enriched_claim["adjusted_trust_score"]
                )
            except (ValueError, TypeError):
                enriched_claim["adjusted_trust_score"] = claim.get("trust_score", 5)

        logger.info(
            f"Evidence finder done: "
            f"'{claim_text[:30]}' → "
            f"{evidence_data.get('verification_status', 'unknown')}"
        )

        return {
            "claims_with_evidence": [enriched_claim]
        }

    except Exception as e:
        logger.error(
            f"Evidence finder failed for claim "
            f"'{claim_text[:30]}': {e}"
        )

        enriched_claim = {
            **claim,
            "evidence_found": False,
            "verification_status": "unverified",
            "verification_notes": f"Evidence lookup failed: {str(e)}",
        }

        return {
            "claims_with_evidence": [enriched_claim]
        }
    
    
    
# NODE 3 → Extract Implementation Guide
   
def implementation_extractor_node(state: PaperAnalysisState) -> Dict[str, Any]:
    
    logger.info("NODE 3: Implementation Extractor starting")
    
    # Get paper text
    paper_text = state["paper_text"]
    
    # Reduce very large text
    if len(paper_text) > 12000:
        relevant_text = paper_text[:8000] + "\n...[middle section omitted]...\n" + paper_text[-2000:]
    else:
        relevant_text = paper_text
        
        
    user_prompt = f"""Analyze this research paper and extract implementation guidance.

PAPER:
{relevant_text}

Return a JSON object with this EXACT structure:
{{
  "summary": "2-3 sentence description of what this paper implements",
  "core_technique": "the main algorithm, model, or approach in simple terms",
  "steps": [
    "Step 1: description",
    "Step 2: description",
    "..."
  ],
  "requirements": [
    "Python 3.8+",
    "PyTorch 2.0",
    "specific library or tool"
  ],
  "code_example": "# short Python pseudocode showing the core idea\\nimport ...",
  "difficulty": "beginner" | "intermediate" | "advanced" | "research-level",
  "time_estimate": "e.g. 1-2 days, 1-2 weeks, 1-3 months",
  "key_challenges": [
    "potential difficulty 1",
    "potential difficulty 2"  
  ],
  "datasets_needed": ["dataset name or 'custom data'"],
  "compute_requirements": "e.g. single GPU, 8xA100, CPU only"
}}

Be specific and practical. A developer should be able to start implementing after reading this.
Return ONLY the JSON object."""

    IMPLEMENTATION_SYSTEM = """You are a software engineer specializing in 
implementing research papers as working code.

Given a research paper, you extract actionable implementation guidance.
Think from the perspective of a developer who wants to reproduce the paper's results.

Focus on:
- What the core algorithm or technique IS
- What libraries and tools are needed
- Step-by-step implementation plan
- Realistic difficulty and time assessment
- Any pitfalls or gotchas

RULES:
1. Return ONLY valid JSON. No explanation. No markdown.
2. Be realistic and specific - vague guidance helps no one.
3. If the paper does not provide enough implementation detail, say so honestly."""

    llm = get_llm(temperature=0.3)
    
    try:
        response = llm.invoke([
            SystemMessage(content=IMPLEMENTATION_SYSTEM),
            HumanMessage(content=user_prompt)
        ])
        
        content = normalize_llm_content(response.content)
        implementation = safe_parse_json_dict(content)
        
        # Convert string → list if needed
        if isinstance(implementation.get("steps"), str):
            implementation["steps"] = [implementation["steps"]]
        
        # Requirements list
        if isinstance(implementation.get("requirements"), str):
            implementation["requirements"] = [implementation["requirements"]]
        
         # Challenges list
        if isinstance(implementation.get("key_challenges"), str):
            implementation["key_challenges"] = [implementation["key_challenges"]]
        
        logger.info(f"Implementation extractor done: {len(implementation.get('steps', []))} steps")
        
        return {"implementation": implementation}
        
    except Exception as e:
        logger.error(f"Implementation extractor failed: {e}")
        # Return a minimal fallback implementation guide
        return {
            "implementation": {
                "summary": "Implementation guide extraction failed.",
                "core_technique": "See paper for details",
                "steps": ["Read the paper's methodology section"],
                "requirements": ["See paper for specific requirements"],
                "code_example": "# See paper for code details",
                "difficulty": "unknown",
                "time_estimate": "unknown",
                "key_challenges": ["Manual review required"],
                "datasets_needed": ["unknown"],
                "compute_requirements": "unknown"
            },
            "errors": [f"Implementation extraction failed: {str(e)}"]
        }
    
# NODE 4 → Merge Final Results
    
def merge_node(state: PaperAnalysisState) -> Dict[str, Any]:
    
    logger.info("NODE 4: Merge node starting")
    
    # Original claims
    claims = state.get("claims", [])
    
    # Claims with evidence
    claims_with_evidence = state.get("claims_with_evidence", [])
    
    processed_texts = set()
    
    # Track processed claims
    for c in claims_with_evidence:
        key = re.sub(r'[^a-z0-9]', '', c.get("claim_text", "").lower())[:50]
        processed_texts.add(key)
        
    # Add missing claims
    for claim in claims:
        key = re.sub(r'[^a-z0-9]', '', claim.get("claim_text", "").lower())[:50]
        if key not in processed_texts:
            logger.warning(f"Claim missing evidence: {claim.get('claim_text', '')[:40]}")
            claims_with_evidence.append({
                **claim,
                "evidence_found":      False,
                "verification_status": "unverified",
                "verification_notes":  "Evidence verification was not completed",
            })
    
    # Sort by page + line        
    claims_with_evidence.sort(
        key=lambda c: (c.get("page", 0), c.get("line", 0))
    )
    
    # Total claims
    total = len(claims_with_evidence)
    verified_count = sum(
        1 for c in claims_with_evidence
        if c.get("verification_status") == "verified"
    )
    
    logger.info(f"Merge complete: {total} claims, {verified_count} verified")
    
    return {
        "claims_with_evidence": claims_with_evidence,
        "current_step":         f"Complete: {total} claims, {verified_count} verified"
    }