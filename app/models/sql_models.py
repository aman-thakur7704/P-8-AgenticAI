from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, Float, JSON
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.database import Base

def utc_now():
    return datetime.now(timezone.utc)

class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    mrn = Column(String(64), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    age = Column(Integer, nullable=True)
    gender = Column(String(32), nullable=True)
    contact_phone = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=utc_now)

    cases = relationship("CaseFile", back_populates="patient", cascade="all, delete-orphan")

class CaseFile(Base):
    __tablename__ = "case_files"

    id = Column(Integer, primary_key=True, index=True)
    case_identifier = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    raw_text = Column(Text, nullable=False)
    admission_date = Column(String(64), nullable=True)
    discharge_date = Column(String(64), nullable=True)
    primary_condition = Column(String(128), nullable=True)
    is_synthetic_benchmark = Column(Boolean, default=False)
    expected_interactions = Column(JSON, nullable=True)  # Seeded interactions for evaluation
    expected_missing_fields = Column(JSON, nullable=True)  # Seeded missing fields for evaluation
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=True)
    created_at = Column(DateTime, default=utc_now)

    patient = relationship("Patient", back_populates="cases")
    pipeline_runs = relationship("PipelineRun", back_populates="case_file", cascade="all, delete-orphan")

class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("case_files.id"), nullable=False)
    status = Column(String(64), default="PENDING", index=True)  
    # States: PENDING, RUNNING, SAFETY_CHECKED, SAFETY_FLAGGED, PENDING_DOCTOR_SIGN_OFF, APPROVED, RELEASED, FAILED
    current_agent = Column(String(64), nullable=True)
    start_time = Column(DateTime, default=utc_now)
    end_time = Column(DateTime, nullable=True)
    total_duration_ms = Column(Float, nullable=True)
    safety_checkpoint_passed = Column(Boolean, default=False)
    error_message = Column(Text, nullable=True)

    case_file = relationship("CaseFile", back_populates="pipeline_runs")
    audit_logs = relationship("AgentAuditLog", back_populates="pipeline_run", cascade="all, delete-orphan")
    discharge_package = relationship("DischargePackage", back_populates="pipeline_run", uselist=False, cascade="all, delete-orphan")
    interactions = relationship("DrugInteractionRecord", back_populates="pipeline_run", cascade="all, delete-orphan")

class AgentAuditLog(Base):
    __tablename__ = "agent_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    pipeline_run_id = Column(Integer, ForeignKey("pipeline_runs.id"), nullable=False)
    agent_name = Column(String(64), nullable=False)
    step_number = Column(Integer, nullable=False)
    status = Column(String(32), default="SUCCESS")  # SUCCESS, WARNING, FAILED
    start_time = Column(DateTime, default=utc_now)
    end_time = Column(DateTime, nullable=True)
    duration_ms = Column(Float, nullable=True)
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    missing_fields_found = Column(JSON, nullable=True)
    details = Column(JSON, nullable=True)

    pipeline_run = relationship("PipelineRun", back_populates="audit_logs")

class DischargePackage(Base):
    __tablename__ = "discharge_packages"

    id = Column(Integer, primary_key=True, index=True)
    pipeline_run_id = Column(Integer, ForeignKey("pipeline_runs.id"), nullable=False)
    case_id = Column(Integer, ForeignKey("case_files.id"), nullable=False)
    patient_mrn = Column(String(64), nullable=True)
    patient_name = Column(String(255), nullable=True)
    
    summary_text = Column(Text, nullable=False)
    diagnoses_json = Column(JSON, nullable=True)
    procedures_json = Column(JSON, nullable=True)
    medication_schedule_json = Column(JSON, nullable=True)
    flagged_interactions_json = Column(JSON, nullable=True)
    guideline_citations_json = Column(JSON, nullable=True)
    follow_up_slots_json = Column(JSON, nullable=True)
    missing_fields_json = Column(JSON, nullable=True)
    
    safety_status = Column(String(64), default="PASSED")  # PASSED, CRITICAL_WARNING, REJECTED
    release_status = Column(String(64), default="DRAFT", index=True) 
    # DRAFT, PENDING_DOCTOR_SIGN_OFF, APPROVED, RELEASED, REJECTED

    created_at = Column(DateTime, default=utc_now)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now)

    pipeline_run = relationship("PipelineRun", back_populates="discharge_package")
    signoff = relationship("DoctorSignOff", back_populates="package", uselist=False, cascade="all, delete-orphan")
    appointments = relationship("ScheduledAppointment", back_populates="package", cascade="all, delete-orphan")

class DoctorSignOff(Base):
    __tablename__ = "doctor_signoffs"

    id = Column(Integer, primary_key=True, index=True)
    discharge_package_id = Column(Integer, ForeignKey("discharge_packages.id"), nullable=False)
    doctor_id = Column(String(64), nullable=False)
    doctor_name = Column(String(255), nullable=False)
    doctor_license = Column(String(64), nullable=False)
    department = Column(String(128), default="General Medicine")
    decision = Column(String(32), nullable=False)  # APPROVED, REJECTED, REVISION_REQUESTED
    clinical_notes = Column(Text, nullable=True)
    override_reason = Column(Text, nullable=True)
    signature_hash = Column(String(128), nullable=False)
    signed_at = Column(DateTime, default=utc_now)

    package = relationship("DischargePackage", back_populates="signoff")

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False)  # ADMINISTRATOR, DOCTOR, PHARMACIST, NURSE
    doctor_license = Column(String(64), nullable=True)
    department = Column(String(128), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utc_now)

class DrugInteractionRecord(Base):
    __tablename__ = "drug_interactions_detected"

    id = Column(Integer, primary_key=True, index=True)
    pipeline_run_id = Column(Integer, ForeignKey("pipeline_runs.id"), nullable=False)
    drug_a = Column(String(128), nullable=False)
    drug_b = Column(String(128), nullable=False)
    severity = Column(String(32), nullable=False)  # CONTRAINDICATED, MAJOR, MODERATE, MINOR
    mechanism = Column(Text, nullable=True)
    clinical_risk = Column(Text, nullable=True)
    recommended_action = Column(Text, nullable=True)
    detected_at = Column(DateTime, default=utc_now)

    pipeline_run = relationship("PipelineRun", back_populates="interactions")

class ScheduledAppointment(Base):
    __tablename__ = "scheduled_appointments"

    id = Column(Integer, primary_key=True, index=True)
    discharge_package_id = Column(Integer, ForeignKey("discharge_packages.id"), nullable=False)
    slot_id = Column(String(64), nullable=False)
    specialty = Column(String(128), nullable=False)
    provider_name = Column(String(255), nullable=False)
    clinic_location = Column(String(255), nullable=False)
    appointment_time = Column(String(64), nullable=False)
    timeframe_recommended = Column(String(64), nullable=True)
    prep_instructions = Column(Text, nullable=True)
    status = Column(String(32), default="CONFIRMED")
    booked_at = Column(DateTime, default=utc_now)

    package = relationship("DischargePackage", back_populates="appointments")
