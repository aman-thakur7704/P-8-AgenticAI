from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

class MedicationItem(BaseModel):
    name: str
    dosage: str
    frequency: str
    route: str = "Oral"
    duration: Optional[str] = "Ongoing"
    timing: Optional[str] = "Morning"  # Morning, Noon, Evening, Bedtime
    instructions: Optional[str] = "Take with water"
    indication: Optional[str] = None

class DiagnosisItem(BaseModel):
    code: Optional[str] = None
    description: str
    type: str = "Primary"  # Primary or Secondary
    status: str = "Active"

class ProcedureItem(BaseModel):
    code: Optional[str] = None
    name: str
    date_performed: Optional[str] = None
    outcome: Optional[str] = "Completed without immediate complications"

class DrugInteraction(BaseModel):
    drug_a: str
    drug_b: str
    severity: str  # CONTRAINDICATED, MAJOR, MODERATE, MINOR
    mechanism: str
    clinical_risk: str
    recommended_action: str
    alert_level: str = "WARNING"  # CRITICAL, WARNING, INFO

class GuidelineCitation(BaseModel):
    guideline_id: str
    title: str
    organization: str
    evidence_level: str
    recommendation: str
    relevance_score: float = 0.0

class FollowUpSlot(BaseModel):
    slot_id: str
    specialty: str
    provider_name: str
    clinic_location: str
    appointment_time: str
    timeframe_recommended: str
    prep_instructions: str
    status: str = "BOOKED"

class DoctorSignOffRequest(BaseModel):
    package_id: int
    doctor_id: Optional[str] = Field(default=None, json_schema_extra={"example": "DOC-44821"})
    doctor_name: Optional[str] = Field(default=None, json_schema_extra={"example": "Dr. Sarah Mitchell, MD"})
    doctor_license: Optional[str] = Field(default=None, json_schema_extra={"example": "MD-98741-CA"})
    department: Optional[str] = Field(default="Internal Medicine")
    decision: str = Field(..., json_schema_extra={"example": "APPROVED"})  # APPROVED, REJECTED, REVISION_REQUESTED
    clinical_notes: Optional[str] = Field(default="Discharge package reviewed and clinically approved.")
    clinical_override_reason: Optional[str] = Field(default=None, description="Mandatory detailed clinical override justification when package is marked SAFETY_FLAGGED")

class UserLoginRequest(BaseModel):
    username: str
    password: str

class UserCreateRequest(BaseModel):
    username: str
    password: str
    full_name: str
    role: str  # ADMINISTRATOR, DOCTOR, PHARMACIST, NURSE
    doctor_license: Optional[str] = None
    department: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    doctor_license: Optional[str] = None
    department: Optional[str] = None
    is_active: bool

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class DoctorSignOffResponse(BaseModel):
    id: int
    package_id: int
    doctor_name: str
    decision: str
    signature_hash: str
    signed_at: str
    release_status: str

class PipelineRunResponse(BaseModel):
    pipeline_run_id: int
    case_id: int
    status: str
    safety_checkpoint_passed: bool
    total_duration_ms: Optional[float]
    package_id: Optional[int]
    release_status: Optional[str]
    audit_logs: List[Dict[str, Any]]
    package: Optional[Dict[str, Any]]

class EvaluationResult(BaseModel):
    total_cases: int
    total_seeded_interactions: int
    detected_seeded_interactions: int
    interaction_detection_rate: float
    seeded_missing_fields_total: int
    detected_missing_fields_total: int
    missing_field_accuracy: float
    safety_violations_caught: int
    average_pipeline_latency_ms: float
    case_breakdown: List[Dict[str, Any]]
