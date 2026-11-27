# Model Context Protocol (MCP) Servers for Clinical Discharge System
from app.mcp_servers.medication_safety_server import mcp as medication_safety_mcp
from app.mcp_servers.guideline_rag_server import mcp as guideline_rag_mcp
from app.mcp_servers.scheduling_server import mcp as scheduling_mcp
from app.mcp_servers.fhir_server import mcp as fhir_mcp

__all__ = [
    "medication_safety_mcp",
    "guideline_rag_mcp",
    "scheduling_mcp",
    "fhir_mcp"
]
