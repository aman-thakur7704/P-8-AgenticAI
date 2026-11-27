from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime, timezone
from app.models.schemas import (
    MedicationItem, 
    DiagnosisItem, 
    ProcedureItem, 
    DrugInteraction, 
    GuidelineCitation, 
    FollowUpSlot
)

class AgentExecutionStep(BaseModel):
    agent_name: str
    step_number: int
    status: str = "SUCCESS"  # SUCCESS, WARNING, FAILED
    duration_ms: float = 0.0
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    input_snapshot: Dict[str, Any] = Field(default_factory=dict)
    output_snapshot: Dict[str, Any] = Field(default_factory=dict)
    alerts: List[str] = Field(default_factory=list)

class PatientRecordState(BaseModel):
    """
    Shared Patient Record carried through every stage of the multi-agent pipeline.
    Agents read from and enrich this state sequentially.
    """
    # Core identifiers & Raw Ingestion
    case_id: int
    case_identifier: str
    patient_mrn: Optional[str] = None
    patient_name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    admission_date: Optional[str] = None
    discharge_date: Optional[str] = None
    raw_case_text: str = ""
    attending_physician: Optional[str] = None
    hospital_course: str = ""
    original_followup_instructions: str = ""

    # Structured Extractions (Record Reader Agent)
    diagnoses: List[DiagnosisItem] = Field(default_factory=list)
    procedures: List[ProcedureItem] = Field(default_factory=list)
    extracted_medications: List[MedicationItem] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    vitals: Dict[str, Any] = Field(default_factory=dict)
    key_labs: Dict[str, Any] = Field(default_factory=dict)
    missing_fields: List[str] = Field(default_factory=list)
    documentation_status: Dict[str, Any] = Field(default_factory=dict)

    # Medication Reconciliation (Medication Reconciliation Agent)
    reconciled_medications: List[MedicationItem] = Field(default_factory=list)
    flagged_interactions: List[DrugInteraction] = Field(default_factory=list)
    medication_schedule: Dict[str, List[Dict[str, Any]]] = Field(default_factory=dict)
    has_critical_interactions: bool = False

    # Care Guidelines & Evidence (Guideline Retrieval Agent)
    retrieved_guidelines: List[GuidelineCitation] = Field(default_factory=list)
    care_instructions: List[str] = Field(default_factory=list)
    red_flag_warnings: List[str] = Field(default_factory=list)
    dietary_lifestyle_advice: List[str] = Field(default_factory=list)
    recommended_followup_days: Dict[str, int] = Field(default_factory=dict)

    # Follow-up Scheduling (Follow-up Scheduler Agent)
    booked_appointments: List[FollowUpSlot] = Field(default_factory=list)
    scheduling_status: str = "PENDING"

    # Safety Checkpoint & Discharge Release (Discharge Manager)
    safety_checkpoint_passed: bool = False
    safety_checkpoint_notes: List[str] = Field(default_factory=list)
    discharge_summary_markdown: str = ""
    patient_instructions_markdown: str = ""
    discharge_package_id: Optional[int] = None
    pipeline_status: str = "INITIALIZED"  # INITIALIZED, IN_PROGRESS, SAFETY_HELD, READY_FOR_SIGN_OFF, APPROVED, RELEASED

    # Audit Trail Memory
    audit_history: List[AgentExecutionStep] = Field(default_factory=list)

    def add_audit_step(self, step: AgentExecutionStep):
        self.audit_history.append(step)

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()
