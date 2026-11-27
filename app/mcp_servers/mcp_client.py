"""
Client interface for Clinical MCP Servers.
Enables agents and workflow nodes to invoke MCP tools directly or via IPC/network,
with input validation, error handling, telemetry, and execution logging.
"""

import logging
import time
from typing import Dict, Any, List, Optional
from app.mcp_servers.medication_safety_server import (
    check_drug_interactions as mcp_check_interactions,
    verify_maximum_dosage as mcp_verify_dosage,
    check_drug_lab_contraindications as mcp_check_drug_lab,
    generate_meal_timed_schedule as mcp_generate_schedule
)
from app.mcp_servers.guideline_rag_server import (
    retrieve_clinical_guidelines as mcp_retrieve_guidelines,
    get_disease_red_flags as mcp_get_red_flags,
    get_dietary_lifestyle_guidance as mcp_get_lifestyle
)
from app.mcp_servers.scheduling_server import (
    get_available_appointment_slots as mcp_get_slots,
    book_appointment_slot as mcp_book_slot,
    cancel_appointment_slot as mcp_cancel_slot
)
from app.mcp_servers.fhir_server import (
    export_fhir_discharge_bundle as mcp_export_fhir,
    validate_fhir_r4_resource as mcp_validate_fhir
)

logger = logging.getLogger("mcp.client")

class ClinicalMCPClient:
    """
    Unified client for communicating with the four clinical MCP servers.
    Provides structured call logging and error containment.
    """

    def __init__(self):
        self.call_log: List[Dict[str, Any]] = []

    def _log_call(self, server: str, tool: str, params: Dict[str, Any], duration_ms: float, success: bool, error: Optional[str] = None):
        self.call_log.append({
            "timestamp": time.time(),
            "server": server,
            "tool": tool,
            "params": params,
            "duration_ms": duration_ms,
            "success": success,
            "error": error
        })
        logger.info(f"MCP Call completed: {server}::{tool} in {duration_ms}ms (success={success})")

    # 1. Medication Safety Server Tools
    def check_drug_interactions(self, medications: List[str], labs: Optional[Dict[str, float]] = None) -> List[Dict[str, Any]]:
        t0 = time.perf_counter()
        try:
            res = mcp_check_interactions(medications=medications, labs=labs)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Medication Safety Server", "check_drug_interactions", {"med_count": len(medications)}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Medication Safety Server", "check_drug_interactions", {"med_count": len(medications)}, dur, False, str(e))
            raise e

    def verify_maximum_dosage(self, drug_name: str, dosage: str, frequency: str) -> Dict[str, Any]:
        t0 = time.perf_counter()
        try:
            res = mcp_verify_dosage(drug_name=drug_name, dosage=dosage, frequency=frequency)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Medication Safety Server", "verify_maximum_dosage", {"drug": drug_name}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Medication Safety Server", "verify_maximum_dosage", {"drug": drug_name}, dur, False, str(e))
            raise e

    def check_drug_lab_contraindications(self, medications: List[str], potassium: Optional[float] = None, egfr: Optional[float] = None) -> List[Dict[str, Any]]:
        t0 = time.perf_counter()
        try:
            res = mcp_check_drug_lab(medications=medications, potassium=potassium, egfr=egfr)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Medication Safety Server", "check_drug_lab_contraindications", {"med_count": len(medications)}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Medication Safety Server", "check_drug_lab_contraindications", {"med_count": len(medications)}, dur, False, str(e))
            raise e

    def generate_medication_schedule(self, medications: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        t0 = time.perf_counter()
        try:
            res = mcp_generate_schedule(medications=medications)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Medication Safety Server", "generate_meal_timed_schedule", {"med_count": len(medications)}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Medication Safety Server", "generate_meal_timed_schedule", {"med_count": len(medications)}, dur, False, str(e))
            raise e

    # 2. Clinical Guideline Retrieval Server Tools
    def retrieve_guidelines(self, query: str, condition: Optional[str] = None, top_k: int = 3) -> List[Dict[str, Any]]:
        t0 = time.perf_counter()
        try:
            res = mcp_retrieve_guidelines(query=query, condition=condition, top_k=top_k)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Clinical Guideline Retrieval Server", "retrieve_clinical_guidelines", {"query": query}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Clinical Guideline Retrieval Server", "retrieve_clinical_guidelines", {"query": query}, dur, False, str(e))
            raise e

    def get_disease_red_flags(self, condition: str) -> List[str]:
        t0 = time.perf_counter()
        try:
            res = mcp_get_red_flags(condition=condition)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Clinical Guideline Retrieval Server", "get_disease_red_flags", {"condition": condition}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Clinical Guideline Retrieval Server", "get_disease_red_flags", {"condition": condition}, dur, False, str(e))
            raise e

    def get_dietary_guidance(self, condition: str) -> List[str]:
        t0 = time.perf_counter()
        try:
            res = mcp_get_lifestyle(condition=condition)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Clinical Guideline Retrieval Server", "get_dietary_lifestyle_guidance", {"condition": condition}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Clinical Guideline Retrieval Server", "get_dietary_lifestyle_guidance", {"condition": condition}, dur, False, str(e))
            raise e

    # 3. Hospital Appointment Scheduling Server Tools
    def get_available_slots(self, specialty: str = "Primary Care / Internal Medicine", target_days: int = 7) -> List[Dict[str, Any]]:
        t0 = time.perf_counter()
        try:
            res = mcp_get_slots(specialty=specialty, target_days=target_days)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Hospital Appointment Scheduling Server", "get_available_appointment_slots", {"specialty": specialty}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Hospital Appointment Scheduling Server", "get_available_appointment_slots", {"specialty": specialty}, dur, False, str(e))
            raise e

    def book_appointment_slot(self, specialty: str, target_days: int = 7, timeframe_recommended: str = "Within 7 days", prep_instructions: str = "Bring discharge paperwork", patient_name: str = "Inpatient") -> Dict[str, Any]:
        t0 = time.perf_counter()
        try:
            res = mcp_book_slot(specialty=specialty, target_days=target_days, timeframe_recommended=timeframe_recommended, prep_instructions=prep_instructions, patient_name=patient_name)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Hospital Appointment Scheduling Server", "book_appointment_slot", {"specialty": specialty}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Hospital Appointment Scheduling Server", "book_appointment_slot", {"specialty": specialty}, dur, False, str(e))
            raise e

    def cancel_appointment_slot(self, slot_id: str) -> Dict[str, Any]:
        t0 = time.perf_counter()
        try:
            res = mcp_cancel_slot(slot_id=slot_id)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Hospital Appointment Scheduling Server", "cancel_appointment_slot", {"slot_id": slot_id}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("Hospital Appointment Scheduling Server", "cancel_appointment_slot", {"slot_id": slot_id}, dur, False, str(e))
            raise e

    # 4. FHIR Integration Server Tools
    def export_fhir_bundle(self, package: Dict[str, Any]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        try:
            res = mcp_export_fhir(package=package)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("FHIR Integration Server", "export_fhir_discharge_bundle", {"package_id": package.get("id")}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("FHIR Integration Server", "export_fhir_discharge_bundle", {"package_id": package.get("id")}, dur, False, str(e))
            raise e

    def validate_fhir_resource(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        t0 = time.perf_counter()
        try:
            res = mcp_validate_fhir(resource=resource)
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("FHIR Integration Server", "validate_fhir_r4_resource", {"resourceType": resource.get("resourceType")}, dur, True)
            return res
        except Exception as e:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            self._log_call("FHIR Integration Server", "validate_fhir_r4_resource", {"resourceType": resource.get("resourceType")}, dur, False, str(e))
            raise e

mcp_client = ClinicalMCPClient()
