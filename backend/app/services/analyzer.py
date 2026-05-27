import os
import re
import json
from groq import Groq
from typing import List, Dict, Any
from dotenv import load_dotenv
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"))

def get_groq_client() -> Groq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY not found in environment variables. "
            "Make sure you have a .env file with GROQ_API_KEY=gsk_..."
        )
    
    return Groq(api_key=api_key)

MODEL_NAME = "llama-3.3-70b-versatile"
CHUNK_SIZE_LINES = 100
OVERLAP_LINES = 15

SYSTEM_PROMPT = """You are a research paper analysis expert. 
Your job is to extract claims from academic research papers.

A CLAIM is a statement where the authors assert something specific:
- Performance claims: "Our method achieves X% accuracy"
- Novelty claims: "We are the first to..."
- Comparison claims: "Our approach outperforms previous work by X"
- Methodology claims: "We propose a new technique that..."

RULES YOU MUST FOLLOW:
1. Return ONLY valid JSON - no explanation, no markdown, no code blocks
2. Only extract claims that are ACTUALLY IN the text provided
3. Include the exact page and line number where the claim appears
4. Be conservative with trust scores - a claim needs real evidence to score 8+
5. If no claims are found, return an empty array: []"""

#   user prompt example to always uses exactly the format 
def build_user_prompt(chunk_text: str) -> str:
    
    return f"""Extract all claims from this research paper section.

TEXT TO ANALYZE:
{chunk_text}

Return a JSON array where each claim has this EXACT structure:
[
  {{
    "claim_text": "brief description of what is claimed",
    "type": "performance",
    "page": 7,
    "line": 34,
    "evidence_quote": "exact words from the paper that support this claim",
    "trust_score": 8,
    "trust_reason": "why you gave this trust score"
  }}
]

TYPE must be one of: "performance", "novelty", "comparison", "methodology"

TRUST SCORE GUIDE:
10: Claim backed by rigorous experiments with clear metrics and statistical tests
8-9: Claim backed by experiments with clear metrics but limited statistical analysis  
6-7: Claim backed by experiments but metrics are vague or conditions unclear
4-5: Claim is stated but experimental evidence is weak or indirect
1-3: Claim appears to be speculation or lacks supporting evidence in the text

Return ONLY the JSON array. No other text."""
    
# Converts our list of line dicts into a readable text string
#     with location tags that the AI can reference
    
#     INPUT:
#     [
#         {"page": 1, "line_on_page": 1, "global_line": 1, "text": "Abstract"},
#         {"page": 1, "line_on_page": 2, "global_line": 2, "text": "In this paper"},
#     ]
    
#     OUTPUT:
#     "[P1 L1] Abstract
#      [P1 L2] In this paper"
def lines_to_tagged_text(lines: List[Dict]) -> str:
    
    tagged_lines = []
    
    for line in lines:
        # Format: [P7 L34] text content
        tag = f"[P{line['page']} L{line['line_on_page']}]"
        tagged_line = f"{tag} {line['text']}"
        tagged_lines.append(tagged_line)
    
    # Join all lines with newlines to create readable text
    return "\n".join(tagged_lines)
  
# Splits the full list of lines into smaller overlapping chunks    
def split_into_chunks(lines: List[Dict]) -> List[List[Dict]]:
    
    chunks = []
    total_lines = len(lines)
    
    start = 0
    
    while start < total_lines:
        end = min(start + CHUNK_SIZE_LINES, total_lines)
        chunk = lines[start:end]
        chunks.append(chunk)
        start += CHUNK_SIZE_LINES - OVERLAP_LINES
        
        logger.info(f"Split {total_lines} lines into {len(chunks)} chunks")
    return chunks
    


def extract_claims_from_chunk(chunk_text: str, client: Groq) -> List[Dict]:
    
    try:
        logger.info(f"Sending chunk to Groq (length: {len(chunk_text)} chars)")
        
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user", 
                    "content": build_user_prompt(chunk_text)
                }
            ],
            
            # 0.1 = mostly deterministic, slight variation allowed
            # 0.0 = completely deterministic (exact same output every time)
            temperature=0.1,
            
            # Maximum tokens in the response
            max_tokens=4000,
        )

        raw_content = response.choices[0].message.content or ""
        logger.info(f"Received response from Groq: {len(raw_content)} chars")
        
        # Parse the JSON from the response
        return parse_json_response(raw_content)
        
    except Exception as e:
        logger.error(f"Error calling Groq API: {e}")
        # Return empty list instead of crashing
        # This way, one failed chunk does not kill the whole analysis
        return []

#    Takes the raw text from Groq and extracts valid JSON from it    
def parse_json_response(raw_content: str) -> List[Dict]:
    
    content = raw_content.strip()
    
    # ATTEMPT 1: Direct JSON parse
    try:
        result = json.loads(content)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        pass
    
    # ATTEMPT 2: Find JSON array using regex
    try:
        match = re.search(r'\[.*\]', content, re.DOTALL)
        if match:
            json_str = match.group(0)
            # match.group(0) = the text that matched our pattern
            result = json.loads(json_str)
            if isinstance(result, list):
                return result
    except (json.JSONDecodeError, AttributeError):
        pass
    
    # ATTEMPT 3: Look for markdown code blocks
    # AI sometimes returns: ```json\n[...]\n```
    
    try:
        if "```" in content:
            # Split on ``` to get the content inside code blocks
            parts = content.split("```")
            for part in parts:
                part = part.strip()
                # Remove "json" language identifier if present
                if part.startswith("json"):
                    part = part[4:].strip()  # remove first 4 chars ("json")
                try:
                    result = json.loads(part)
                    if isinstance(result, list):
                        return result
                except json.JSONDecodeError:
                    continue  # try next part
    except Exception:
        pass
    
    # If all attempts failed, log a warning and return empty list
    logger.warning(f"Could not parse JSON from response: {content[:200]}...")
    return []
    

def deduplicate_claims(all_claims: List[Dict]) -> List[Dict]:
    
    seen_claims = {}
    
    for claim in all_claims:

        raw_text = claim.get("claim_text", "")
        
        simplified = re.sub(r'[^a-z0-9\s]', '', raw_text.lower())

        key = simplified[:60].strip()
        
        if not key:
            continue  
        
        if key not in seen_claims:

            seen_claims[key] = claim
        else:

            existing_score = seen_claims[key].get("trust_score", 0)
            new_score = claim.get("trust_score", 0)
            if new_score > existing_score:
                seen_claims[key] = claim
    
    # Convert dict values back to a list
    unique_claims = list(seen_claims.values())
    logger.info(f"Deduplication: {len(all_claims)} → {len(unique_claims)} claims")
    return unique_claims


# Checks if a claim has all required fields with valid values
def validate_claim(claim: Dict) -> bool:
    
    required_fields = ["claim_text", "type", "page", "line", "trust_score"]
    valid_types = ["performance", "novelty", "comparison", "methodology"]
    
    for field in required_fields:
        if field not in claim:
            logger.warning(f"Claim missing required field: {field}")
            return False
    
    if claim["type"] not in valid_types:
        logger.warning(f"Invalid claim type: {claim['type']}")
        claim["type"] = "methodology"
    
    if not isinstance(claim["page"], (int, float)):
        logger.warning(f"Invalid page value: {claim['page']}")
        return False
    
    # Trust score must be 1-10
    score = claim.get("trust_score", 0)
    if not isinstance(score, (int, float)) or score < 1 or score > 10:
        claim["trust_score"] = 5  # default to 5 instead of rejecting
    
    claim["page"] = int(claim["page"])
    claim["line"] = int(claim.get("line", 1))
    claim["trust_score"] = int(claim["trust_score"])
    
    return True
    
#   MAIN FUNCTION - Called from the FastAPI endpoint
def analyze_paper(lines: List[Dict]) -> Dict[str, Any]:
    
    try:
        client = get_groq_client()
        
        chunks = split_into_chunks(lines)
        
        all_claims = []
        
        for chunk_index, chunk in enumerate(chunks):
            logger.info(f"Processing chunk {chunk_index + 1}/{len(chunks)}")
            
            chunk_text = lines_to_tagged_text(chunk)
            
            chunk_claims = extract_claims_from_chunk(chunk_text, client)
            logger.info(f"Chunk {chunk_index + 1}: found {len(chunk_claims)} claims")
            
            all_claims.extend(chunk_claims)
        
        # Validate all claims (remove malformed ones)
        valid_claims = [c for c in all_claims if validate_claim(c)]
        logger.info(f"Valid claims after validation: {len(valid_claims)}")
        
        # Remove duplicates from overlapping chunks
        unique_claims = deduplicate_claims(valid_claims)
        
        # Sort claims by page and line number (reading order)
        unique_claims.sort(key=lambda c: (c["page"], c["line"]))
        # lambda c: (c["page"], c["line"]) means:
        # "sort by page first, then by line within same page"
        # Tuples compare element by element: (7, 34) < (7, 40) < (8, 1)
        
        logger.info(f"Analysis complete: {len(unique_claims)} unique claims found")
        
        return {
            "success": True,
            "total_claims": len(unique_claims),
            "claims": unique_claims
        }
        
    except Exception as e:
        logger.error(f"Analysis failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "claims": []
        }