"""
Clinical Guideline Retrieval MCP Server.
Exposes clinical evidence and guideline search tools via Model Context Protocol (MCP):
- retrieve_clinical_guidelines: Searches curated clinical guidelines using hybrid retrieval.
- get_disease_red_flags: Returns critical alert signs requiring urgent medical evaluation.
- get_dietary_lifestyle_guidance: Returns guideline-recommended nutrition and lifestyle modifications.
"""

import logging
from typing import List, Dict, Any, Optional
from mcp.server.fastmcp import FastMCP
from app.tools.guideline_rag_tool import GuidelineRAGTool

logger = logging.getLogger("mcp.guidelines")
mcp = FastMCP("Clinical Guideline Retrieval MCP Server")
_rag_tool = GuidelineRAGTool()

@mcp.tool()
def retrieve_clinical_guidelines(query: str, condition: Optional[str] = None, top_k: int = 3) -> List[Dict[str, Any]]:
    """
    Retrieves evidence-based clinical practice guideline citations matching
    the patient's primary condition or query, including document title, organization,
    evidence level, and relevance score.
    """
    logger.info(f"MCP Tool [retrieve_clinical_guidelines] query='{query}' condition='{condition}'")
    citations = _rag_tool.retrieve_guidelines(query=query, condition=condition, top_k=top_k)
    return [c.model_dump() for c in citations]

@mcp.tool()
def get_disease_red_flags(condition: str) -> List[str]:
    """
    Returns critical 'red flag' warning symptoms for a specific clinical diagnosis
    that mandate immediate physician contact or emergency department evaluation.
    """
    logger.info(f"MCP Tool [get_disease_red_flags] condition='{condition}'")
    return _rag_tool.get_red_flags_for_condition(condition)

@mcp.tool()
def get_dietary_lifestyle_guidance(condition: str) -> List[str]:
    """
    Returns evidence-based dietary, exercise, and lifestyle recommendations
    for post-discharge recovery (e.g., sodium restriction, fluid limits, smoking cessation).
    """
    logger.info(f"MCP Tool [get_dietary_lifestyle_guidance] condition='{condition}'")
    return _rag_tool.get_dietary_guidance_for_condition(condition)

if __name__ == "__main__":
    mcp.run()
