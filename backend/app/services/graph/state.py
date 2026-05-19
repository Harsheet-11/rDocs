from typing import TypedDict, List, Dict, Any, Optional, Annotated
import operator

class PaperAnalysisState(TypedDict):
    
    # INPUT FIELDS (set before pipeline starts)
    lines: List[Dict[str, Any]]
    paper_id: int
    paper_text: str
    
    # PIPELINE OUTPUT FIELDS (filled by nodes as pipeline runs)
    claims: List[Dict[str, Any]]
    claims_with_evidence: Annotated[List[Dict[str, Any]], operator.add]
    implementation: Dict[str, Any]
    current_claim: Dict[str, Any]
    
    # METADATA FIELDS (for progress tracking and debugging)
    current_step: str
    errors: Annotated[List[str], operator.add]
    total_claims_found: int