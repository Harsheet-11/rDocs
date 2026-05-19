from typing import List, Dict, Any
from langgraph.graph import StateGraph, START, END

from langgraph.constants import Send

from .state import PaperAnalysisState
from .nodes import (
    claim_extractor_node,
    evidence_finder_node,
    implementation_extractor_node,
    merge_node,
)

import logging
logger = logging.getLogger(__name__)

# backend/app/services/graph/pipeline.py
# CHANGE: route_to_evidence_finders()
# Instead of running ALL claims in parallel,
# limit to 5 at a time to avoid rate limits

def route_to_evidence_finders(state: PaperAnalysisState) -> List[Send]:
    
    claims = state.get("claims", [])
    
    if not claims:
        logger.warning("No claims found - skipping evidence finding")
        return []
    
    paper_text = state.get("paper_text", "")
    
    MAX_CLAIMS_TO_VERIFY = 10
    
    # Sort by trust score descending, take top N
    sorted_claims = sorted(
        claims,
        key=lambda c: c.get("trust_score", 0),
        reverse=True
    )
    claims_to_verify = sorted_claims[:MAX_CLAIMS_TO_VERIFY]
    
    logger.info(
        f"Routing {len(claims_to_verify)}/{len(claims)} "
        f"claims to evidence finder (top by trust score)"
    )
    
    sends = []
    for claim in claims_to_verify:
        sends.append(
            Send(
                "evidence_finder",
                {
                    "current_claim": claim,
                    "paper_text": paper_text,
                }
            )
        )
    
    return sends
    
    


def evidence_finder_wrapper(state: PaperAnalysisState) -> Dict[str, Any]:
    
    claim = state.get("current_claim", {})
    return evidence_finder_node(state, claim)

def build_pipeline():
    
    graph = StateGraph(PaperAnalysisState)
    
    graph.add_node("claim_extractor",         claim_extractor_node)
    graph.add_node("evidence_finder",         evidence_finder_wrapper)
    graph.add_node("implementation_extractor", implementation_extractor_node)
    graph.add_node("merge",                   merge_node)
    
    
    graph.add_edge(START, "claim_extractor")
    
    
    graph.add_conditional_edges(
        "claim_extractor",              
        route_to_evidence_finders,      
        
    )
    
    
    graph.add_edge("claim_extractor", "implementation_extractor")
    
    graph.add_edge("evidence_finder",         "merge")
    graph.add_edge("implementation_extractor", "merge")
    
    # merge → END
    graph.add_edge("merge", END)
    
    compiled = graph.compile()
    
    logger.info("LangGraph pipeline compiled successfully")
    return compiled
    
def run_pipeline(lines: List[Dict], paper_id: int) -> Dict[str, Any]:
    
    logger.info(f"Starting pipeline for paper_id={paper_id}, {len(lines)} lines")
    
    pipeline = build_pipeline()
    
    initial_state: PaperAnalysisState = {
        "lines":                lines,       # input - all paper lines
        "paper_id":             paper_id,    # input - database ID
        "paper_text":          "",           # filled by claim_extractor
        "claims":              [],           # filled by claim_extractor
        "claims_with_evidence": [],          # filled by evidence_finder nodes
        "implementation":      {},           # filled by implementation_extractor
        "current_claim":       {},
        "current_step":        "Starting analysis...",
        "errors":              [],
        "total_claims_found":  0,
    }
    
    try:
        final_state = pipeline.invoke(initial_state)
        claims       = final_state.get("claims_with_evidence", [])
        implementation = final_state.get("implementation", {})
        errors         = final_state.get("errors", [])
        
        verified = sum(
            1 for c in claims
            if c.get("verification_status") == "verified"
        )
        
        if errors:
            logger.warning(f"Pipeline completed with {len(errors)} errors: {errors}")
        
        logger.info(f"Pipeline done: {len(claims)} claims, {verified} verified")
        
        return {
            "success":        True,
            "claims":         claims,
            "implementation": implementation,
            "total_claims":   len(claims),
            "verified_claims": verified,
            "errors":         errors,
        }
        
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
        return {
            "success":        False,
            "error":          str(e),
            "claims":         [],
            "implementation": {},
            "total_claims":   0,
            "verified_claims": 0,
        }