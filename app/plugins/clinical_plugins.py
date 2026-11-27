import logging
from typing import List, Dict, Any, Optional
from semantic_kernel.functions import kernel_function
from app.tools.interaction_check_tool import InteractionCheckTool
from app.tools.availability_tool import AvailabilityTool
from app.tools.guideline_rag_tool import GuidelineRAGTool

logger = logging.getLogger("clinical_discharge.plugins")

class RecordReaderPlugin:
    """Microsoft Semantic Kernel Plugin: Record Reader Clinical NLP & Extraction."""

    @kernel_function(
        name="extract_clinical_entities",
        description="Extracts structured demographics, diagnoses (ICD-10), inpatient procedures, and discharge medications from raw patient case notes."
    )
    def extract_clinical_entities(self, raw_case_text: str) -> Dict[str, Any]:
        from app.pipeline.state import PatientRecordState
        from app.agents.record_reader_agent import RecordReaderAgent

        dummy_state = PatientRecordState(
            case_id=0,
            case_identifier="KERNEL-PARSE",
            raw_case_text=raw_case_text
        )
        agent = RecordReaderAgent()
        enriched = agent.process(dummy_state)
        return {
            "mrn": enriched.patient_mrn,
            "patient_name": enriched.patient_name,
            "age": enriched.age,
            "gender": enriched.gender,
            "admission_date": enriched.admission_date,
            "discharge_date": enriched.discharge_date,
            "diagnoses": [d.model_dump() for d in enriched.diagnoses],
            "procedures": [p.model_dump() for p in enriched.procedures],
            "medications": [m.model_dump() for m in enriched.extracted_medications],
            "allergies": enriched.allergies,
            "missing_fields": enriched.missing_fields
        }

class MedicationReconciliationPlugin:
    """Microsoft Semantic Kernel Plugin: Pharmacology Interaction Screening & Dosing."""

    def __init__(self, interaction_tool: Optional[InteractionCheckTool] = None):
        self.tool = interaction_tool or InteractionCheckTool()

    @kernel_function(
        name="check_drug_interactions",
        description="Cross-checks a list of medication names against evidence-based pharmacology rules to identify contraindications and risks."
    )
    def check_drug_interactions(self, medication_names: List[str]) -> List[Dict[str, Any]]:
        interactions = self.tool.check_medication_list(medication_names)
        return [i.model_dump() for i in interactions]

    @kernel_function(
        name="formulate_medication_timetable",
        description="Organizes active discharge medications into a 4-period meal-adjusted daily administration timetable."
    )
    def formulate_medication_timetable(self, medications: List[Dict[str, Any]]) -> Dict[str, Any]:
        from app.models.schemas import MedicationItem
        from app.pipeline.state import PatientRecordState
        from app.agents.medication_reconciliation_agent import MedicationReconciliationAgent

        state = PatientRecordState(
            case_id=0,
            case_identifier="KERNEL-MEDS",
            extracted_medications=[MedicationItem(**m) for m in medications]
        )
        agent = MedicationReconciliationAgent(self.tool)
        agent.process(state)
        return {
            "reconciled_medications": [m.model_dump() for m in state.reconciled_medications],
            "medication_schedule": state.medication_schedule,
            "has_critical_interactions": state.has_critical_interactions
        }

class GuidelineRAGPlugin:
    """Microsoft Semantic Kernel Plugin: Grounded Care Guidelines RAG Search."""

    def __init__(self, rag_tool: Optional[GuidelineRAGTool] = None):
        self.tool = rag_tool or GuidelineRAGTool()

    @kernel_function(
        name="retrieve_guidelines",
        description="Performs semantic grounded retrieval over clinical care guidelines (ACC/AHA, ADA, GOLD, IDSA, KDIGO) to retrieve evidence levels, monitoring rules, and red flags."
    )
    def retrieve_guidelines(self, query: str, top_k: int = 2) -> Dict[str, Any]:
        matches = self.tool.retrieve(query, top_k=top_k)
        citations = []
        red_flags = []
        lifestyle = []
        followup_days = {}

        for chunk, score in matches:
            citations.append({
                "guideline_id": chunk["guideline_id"],
                "title": chunk["title"],
                "organization": chunk["organization"],
                "evidence_level": chunk["evidence_level"],
                "recommendation": chunk["content"],
                "relevance_score": score
            })
            for rf in chunk.get("red_flags", []):
                if rf not in red_flags:
                    red_flags.append(rf)
            for ls in chunk.get("diet_lifestyle", []):
                if ls not in lifestyle:
                    lifestyle.append(ls)

            spec = chunk.get("followup_specialty", "Primary Care / Internal Medicine")
            days = chunk.get("followup_days", 7)
            followup_days[spec] = days

            if "lab_followup_days" in chunk:
                followup_days["Laboratory Services"] = chunk["lab_followup_days"]

        if "Primary Care / Internal Medicine" not in followup_days:
            followup_days["Primary Care / Internal Medicine"] = 14

        return {
            "citations": citations,
            "red_flags": red_flags,
            "dietary_lifestyle": lifestyle,
            "recommended_followup_days": followup_days
        }

class FollowUpSchedulerPlugin:
    """Microsoft Semantic Kernel Plugin: Provider Calendar & Slot Booking."""

    def __init__(self, availability_tool: Optional[AvailabilityTool] = None):
        self.tool = availability_tool or AvailabilityTool()

    @kernel_function(
        name="book_outpatient_slot",
        description="Interrogates health system clinic provider schedules and books a confirmed outpatient follow-up slot."
    )
    def book_outpatient_slot(
        self, 
        specialty: str, 
        target_days: int, 
        timeframe_recommended: str, 
        prep_instructions: str
    ) -> Dict[str, Any]:
        slot = self.tool.book_slot(
            specialty=specialty,
            target_days=target_days,
            timeframe_recommended=timeframe_recommended,
            prep_instructions=prep_instructions
        )
        return slot.model_dump()

class SafetyCheckpointPlugin:
    """Microsoft Semantic Kernel Plugin: Dual-Gate Safety Checkpoint & Summary Compiler."""

    @kernel_function(
        name="evaluate_safety_checkpoint",
        description="Checks whether any contraindicated interactions or documentation omissions preclude discharge package release."
    )
    def evaluate_safety_checkpoint(
        self, 
        flagged_interactions: List[Dict[str, Any]], 
        missing_fields: List[str]
    ) -> Dict[str, Any]:
        contraindicated = [
            i for i in flagged_interactions 
            if i.get("severity", "").upper() == "CONTRAINDICATED" or i.get("alert_level") == "CRITICAL"
        ]
        safety_passed = len(contraindicated) == 0
        notes = []
        if contraindicated:
            for c in contraindicated:
                notes.append(f"CRITICAL CONTRAINDICATION: {c.get('drug_a')} + {c.get('drug_b')} - {c.get('clinical_risk')}")
        if missing_fields:
            notes.append(f"DOCUMENTATION AUDIT: {len(missing_fields)} missing field(s): {', '.join(missing_fields)}")

        return {
            "safety_passed": safety_passed,
            "safety_notes": notes,
            "suggested_pipeline_status": "SAFETY_FLAGGED" if not safety_passed else "PENDING_DOCTOR_SIGN_OFF"
        }
