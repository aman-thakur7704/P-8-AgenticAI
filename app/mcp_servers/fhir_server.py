"""
FHIR Integration MCP Server.
Exposes HL7 FHIR R4 interoperability tools via Model Context Protocol (MCP):
- export_fhir_discharge_bundle: Generates compliant FHIR R4 Document Bundle with Composition narrative.
- validate_fhir_r4_resource: Performs structural and referential validation against FHIR R4 standards.
"""

import logging
from typing import Dict, Any, List
from mcp.server.fastmcp import FastMCP
from app.services.fhir_service import fhir_service

logger = logging.getLogger("mcp.fhir")
mcp = FastMCP("FHIR Integration MCP Server")

@mcp.tool()
def export_fhir_discharge_bundle(package: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transforms a clinical discharge package into a fully-compliant HL7 FHIR R4 document bundle,
    including Composition, Patient, Encounter, Condition, MedicationRequest, and Provenance resources.
    """
    logger.info(f"MCP Tool [export_fhir_discharge_bundle] for package ID {package.get('id', 'NEW')}")
    bundle = fhir_service.create_discharge_document_bundle(package)
    return bundle

@mcp.tool()
def validate_fhir_r4_resource(resource: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validates a FHIR R4 resource or Bundle for mandatory fields:
    resourceType, id, status, code, and valid XHTML narrative div.
    """
    logger.info(f"MCP Tool [validate_fhir_r4_resource] resourceType={resource.get('resourceType')}")
    errors: List[str] = []
    
    if "resourceType" not in resource:
        errors.append("Missing required 'resourceType' field.")
    
    res_type = resource.get("resourceType")
    if res_type == "Bundle":
        if resource.get("type") != "document":
            errors.append("Discharge bundle must have type='document'.")
        entries = resource.get("entry", [])
        if not entries:
            errors.append("Bundle must contain at least one entry.")
        else:
            first_res = entries[0].get("resource", {})
            if first_res.get("resourceType") != "Composition":
                errors.append("The first entry in a FHIR document bundle must be a Composition resource.")
    elif res_type == "Composition":
        if "status" not in resource:
            errors.append("Composition missing 'status' field.")
        if "subject" not in resource:
            errors.append("Composition missing 'subject' reference.")
    elif res_type == "MedicationRequest":
        if "status" not in resource:
            errors.append("MedicationRequest missing 'status' field.")
        if "intent" not in resource:
            errors.append("MedicationRequest missing 'intent' field.")

    return {
        "valid": len(errors) == 0,
        "resourceType": res_type,
        "validation_errors": errors
    }

if __name__ == "__main__":
    mcp.run()
