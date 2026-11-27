import logging
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from app.database import get_db, db_manager
from app.models.sql_models import (
    CaseFile, 
    Patient, 
    PipelineRun, 
    AgentAuditLog, 
    DischargePackage, 
    DoctorSignOff, 
    ScheduledAppointment,
    User
)
from app.models.schemas import (
    DoctorSignOffRequest, 
    DoctorSignOffResponse,
    DrugInteraction,
    FollowUpSlot
)
from app.pipeline.coordinator import pipeline_coordinator
from app.tools.interaction_check_tool import InteractionCheckTool
from app.tools.availability_tool import AvailabilityTool
from app.tools.guideline_rag_tool import GuidelineRAGTool
from app.evaluation.evaluator import system_evaluator
from app.services.fhir_service import fhir_service
from app.guardrails.clinical_guardrails import ClinicalGuardrailError
from app.auth.security import get_current_active_doctor, get_current_user

logger = logging.getLogger("clinical_discharge.api.routes")
router = APIRouter(prefix="/api", tags=["Clinical Multi-Agent System"])

interaction_tool = InteractionCheckTool()
availability_tool = AvailabilityTool()
guideline_tool = GuidelineRAGTool()

# --- Health & Status ---
@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "active_database": db_manager.active_db_type,
        "database_url": db_manager.active_db_url.split("@")[-1] if "@" in db_manager.active_db_url else db_manager.active_db_url,
        "agents": [a.name for a in pipeline_coordinator.agents],
        "system": "Clinical Multi-Agent Discharge System",
        "version": "1.0.0"
    }

# --- Cases Endpoints ---
@router.get("/cases")
def list_cases(db: Session = Depends(get_db)):
    """List all case files, ensuring 8 synthetic benchmark cases are pre-seeded."""
    stmt = select(CaseFile).order_by(CaseFile.id)
    cases = db.execute(stmt).scalars().all()

    if not cases:
        # Auto-seed benchmark cases if table is empty
        system_evaluator.seed_benchmark_cases(db)
        cases = db.execute(select(CaseFile).order_by(CaseFile.id)).scalars().all()

    return [
        {
            "id": c.id,
            "case_identifier": c.case_identifier,
            "title": c.title,
            "primary_condition": c.primary_condition,
            "admission_date": c.admission_date,
            "discharge_date": c.discharge_date,
            "is_synthetic_benchmark": c.is_synthetic_benchmark,
            "expected_interactions_count": len(c.expected_interactions or []),
            "expected_missing_fields_count": len(c.expected_missing_fields or []),
            "patient_id": c.patient_id
        }
        for c in cases
    ]

@router.get("/cases/{case_id}")
def get_case(case_id: int, db: Session = Depends(get_db)):
    stmt = select(CaseFile).where(CaseFile.id == case_id)
    case_file = db.execute(stmt).scalar_one_or_none()
    if not case_file:
        raise HTTPException(status_code=404, detail="Case not found")

    return {
        "id": case_file.id,
        "case_identifier": case_file.case_identifier,
        "title": case_file.title,
        "raw_text": case_file.raw_text,
        "primary_condition": case_file.primary_condition,
        "admission_date": case_file.admission_date,
        "discharge_date": case_file.discharge_date,
        "expected_interactions": case_file.expected_interactions,
        "expected_missing_fields": case_file.expected_missing_fields
    }

@router.post("/cases")
def create_custom_case(
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db)
):
    """Allows user to upload or enter a custom clinical case file."""
    patient = Patient(
        mrn=payload.get("mrn", f"MRN-CUST-{int(payload.get('case_id', 999))}"),
        full_name=payload.get("patient_name", "Clinical Inpatient"),
        age=payload.get("age", 60),
        gender=payload.get("gender", "Unknown")
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)

    case_file = CaseFile(
        case_identifier=payload.get("case_identifier", f"CUSTOM-{patient.id}"),
        title=payload.get("title", "Custom Inpatient Record"),
        raw_text=payload.get("raw_text", ""),
        admission_date=payload.get("admission_date", "2026-11-20"),
        discharge_date=payload.get("discharge_date", "2026-11-23"),
        primary_condition=payload.get("primary_condition", "Inpatient Admission"),
        is_synthetic_benchmark=False,
        patient_id=patient.id
    )
    db.add(case_file)
    db.commit()
    db.refresh(case_file)

    return {"message": "Custom case created successfully", "case_id": case_file.id}

# --- Multi-Agent Pipeline Endpoints ---
@router.post("/pipeline/run/{case_id}")
def run_pipeline(
    case_id: int, 
    custom_text: Optional[str] = Query(None),
    payload: Optional[Dict[str, Any]] = Body(None),
    db: Session = Depends(get_db)
):
    """Executes the full 5-agent sequential pipeline on a clinical case."""
    text_to_use = None
    if payload and "custom_text" in payload and payload["custom_text"]:
        text_to_use = payload["custom_text"]
    elif custom_text:
        text_to_use = custom_text

    try:
        state = pipeline_coordinator.execute_pipeline(
            case_id=case_id, 
            db=db, 
            custom_raw_text=text_to_use
        )
        return {
            "success": True,
            "case_id": case_id,
            "pipeline_status": state.pipeline_status,
            "safety_checkpoint_passed": state.safety_checkpoint_passed,
            "safety_notes": state.safety_checkpoint_notes,
            "discharge_package_id": state.discharge_package_id,
            "missing_fields": state.missing_fields,
            "flagged_interactions_count": len(state.flagged_interactions),
            "audit_steps": [s.model_dump() for s in state.audit_history]
        }
    except ClinicalGuardrailError as ge:
        logger.warning(f"Clinical input guardrail alert: {ge}")
        raise HTTPException(status_code=400, detail=str(ge))
    except Exception as e:
        logger.exception("Pipeline run failed")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/pipeline/runs")
def list_pipeline_runs(db: Session = Depends(get_db)):
    stmt = select(PipelineRun).order_by(desc(PipelineRun.id)).limit(20)
    runs = db.execute(stmt).scalars().all()
    return [
        {
            "id": r.id,
            "case_id": r.case_id,
            "status": r.status,
            "start_time": r.start_time.isoformat() if r.start_time else None,
            "end_time": r.end_time.isoformat() if r.end_time else None,
            "total_duration_ms": r.total_duration_ms,
            "safety_checkpoint_passed": r.safety_checkpoint_passed
        }
        for r in runs
    ]

@router.get("/pipeline/status/{run_id}")
def get_pipeline_run_status(run_id: int, db: Session = Depends(get_db)):
    stmt = select(PipelineRun).where(PipelineRun.id == run_id)
    run = db.execute(stmt).scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Pipeline run not found")

    # Fetch audit logs
    audit_stmt = select(AgentAuditLog).where(AgentAuditLog.pipeline_run_id == run_id).order_by(AgentAuditLog.step_number)
    logs = db.execute(audit_stmt).scalars().all()

    return {
        "run_id": run.id,
        "case_id": run.case_id,
        "status": run.status,
        "current_agent": run.current_agent,
        "safety_checkpoint_passed": run.safety_checkpoint_passed,
        "duration_ms": run.total_duration_ms,
        "audit_logs": [
            {
                "agent_name": l.agent_name,
                "step_number": l.step_number,
                "status": l.status,
                "duration_ms": l.duration_ms,
                "input_summary": l.input_summary,
                "output_summary": l.output_summary,
                "missing_fields": l.missing_fields_found,
                "details": l.details
            }
            for l in logs
        ]
    }

# --- Discharge Package Endpoints ---
@router.get("/discharge/{package_id}")
def get_discharge_package(package_id: int, db: Session = Depends(get_db)):
    stmt = select(DischargePackage).where(DischargePackage.id == package_id)
    pkg = db.execute(stmt).scalar_one_or_none()
    if not pkg:
        raise HTTPException(status_code=404, detail="Discharge package not found")

    # Check for doctor sign-off
    sig_stmt = select(DoctorSignOff).where(DoctorSignOff.discharge_package_id == package_id)
    signoff = db.execute(sig_stmt).scalar_one_or_none()

    # Generate patient-friendly aftercare guide
    name = pkg.patient_name or "Patient"
    patient_guide_lines = [
        f"# PATIENT AFTER-VISIT CARE GUIDE",
        f"Welcome Home, {name}! This guide helps you manage your recovery safely.",
        "--------------------------------------------------------------------------------",
        "",
        "## 1. What You Were Treated For",
    ]
    for d in (pkg.diagnoses_json or []):
        patient_guide_lines.append(f"- {d.get('description', '')}")
    
    patient_guide_lines.append("\n## 2. Your Daily Medicine Schedule")
    patient_guide_lines.append("Take your medicines at the times below. If you feel sick or dizzy, call your doctor.")
    for slot, meds in (pkg.medication_schedule_json or {}).items():
        if meds:
            patient_guide_lines.append(f"\n### {slot}")
            for m in meds:
                patient_guide_lines.append(f"- {m.get('name', '')} ({m.get('dosage', '')}): {m.get('instructions', '')}")
    
    patient_guide_lines.append("\n## 3. Important Warning Signs (When to Call 911 or Your Doctor)")
    patient_guide_lines.append("- Sudden chest pain, severe shortness of breath, or high fever.")
    patient_guide_lines.append("- Sudden dizziness, confusion, or unable to keep fluids down.")
    patient_guide_lines.append("- Sudden weight gain of 2 to 3 lbs in 24 hours.")

    patient_guide_lines.append("\n## 4. Your Next Doctor Visits")
    for apt in (pkg.follow_up_slots_json or []):
        patient_guide_lines.append(f"- Visit with {apt.get('provider_name', '')} ({apt.get('specialty', '')}) on {apt.get('appointment_time', '')} at {apt.get('clinic_location', '')}.")

    return {
        "id": pkg.id,
        "pipeline_run_id": pkg.pipeline_run_id,
        "case_id": pkg.case_id,
        "patient_mrn": pkg.patient_mrn,
        "patient_name": pkg.patient_name,
        "summary_markdown": pkg.summary_text,
        "patient_guide_markdown": "\n".join(patient_guide_lines),
        "diagnoses": pkg.diagnoses_json,
        "procedures": pkg.procedures_json,
        "medication_schedule": pkg.medication_schedule_json,
        "flagged_interactions": pkg.flagged_interactions_json,
        "guideline_citations": pkg.guideline_citations_json,
        "follow_up_slots": pkg.follow_up_slots_json,
        "missing_fields": pkg.missing_fields_json,
        "safety_status": pkg.safety_status,
        "release_status": pkg.release_status,
        "created_at": pkg.created_at.isoformat() if pkg.created_at else None,
        "signoff": {
            "doctor_name": signoff.doctor_name,
            "doctor_id": signoff.doctor_id,
            "doctor_license": signoff.doctor_license,
            "department": signoff.department,
            "decision": signoff.decision,
            "clinical_notes": signoff.clinical_notes,
            "signature_hash": signoff.signature_hash,
            "signed_at": signoff.signed_at.isoformat()
        } if signoff else None
    }

@router.get("/fhir/package/{package_id}")
@router.get("/fhir/export/{package_id}")
def export_fhir_bundle(package_id: int, db: Session = Depends(get_db)):
    """Exports the discharge package as a standard HL7 FHIR R4 document bundle."""
    pkg_data = get_discharge_package(package_id, db)
    return fhir_service.create_discharge_document_bundle(pkg_data)

@router.get("/discharge/by-run/{run_id}")
def get_discharge_package_by_run(run_id: int, db: Session = Depends(get_db)):
    stmt = select(DischargePackage).where(DischargePackage.pipeline_run_id == run_id)
    pkg = db.execute(stmt).scalar_one_or_none()
    if not pkg:
        raise HTTPException(status_code=404, detail="No discharge package found for this pipeline run")
    return get_discharge_package(pkg.id, db)

# --- Group-of-3 Add-on: Doctor Sign-Off Gate ---
@router.post("/doctor/signoff", response_model=Dict[str, Any])
def doctor_signoff(
    request: DoctorSignOffRequest,
    db: Session = Depends(get_db),
    current_doctor: User = Depends(get_current_active_doctor)
):
    """
    Physician Approval Gatekeeper:
    Clinical package is NOT released until attending physician signs off.
    Enforces server-side identity verification (never trusting frontend-supplied doctor identity).
    Enforces safety policy: SAFETY_FLAGGED packages require explicit clinical override reason.
    Generates verified cryptographic audit verification hash.
    """
    try:
        result = pipeline_coordinator.sign_off_package(request, db, verified_user=current_doctor)
        return {
            "success": True,
            "message": f"Discharge package #{request.package_id} status updated to {result['release_status']}",
            "data": result
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.exception("Doctor sign-off failed")
        raise HTTPException(status_code=500, detail=str(e))

# --- Interactive Clinical Tools API ---
@router.post("/tools/interaction-check")
def test_interaction_checker(drugs: List[str] = Body(..., example=["warfarin", "aspirin", "ibuprofen"])):
    """Directly test pharmacology interaction engine with a list of medications."""
    interactions = interaction_tool.check_medication_list(drugs)
    return {
        "medications_analyzed": drugs,
        "interactions_found_count": len(interactions),
        "interactions": [i.model_dump() for i in interactions]
    }

@router.get("/tools/available-slots")
def get_clinic_slots(
    specialty: str = Query("Cardiology"),
    target_days: int = Query(7)
):
    """Interrogates scheduling provider engine for available outpatient slots."""
    slots = availability_tool.get_available_slots(specialty, target_days)
    return {
        "specialty": specialty,
        "target_days": target_days,
        "slots_found": len(slots),
        "available_slots": slots
    }

@router.get("/guidelines")
def query_guidelines(query: Optional[str] = Query(None)):
    """Search or retrieve clinical care guidelines."""
    if not query:
        return {"guidelines": guideline_tool.guidelines}
    citations = guideline_tool.get_citations(query, top_k=3)
    return {"query": query, "citations": [c.model_dump() for c in citations]}

@router.get("/rag/search")
def rag_search_endpoint(
    query: str = Query(...),
    condition: Optional[str] = Query(None),
    top_k: int = Query(3)
):
    """Hybrid RAG search exposing BM25, dense semantic embeddings, and reranker scores."""
    from app.rag.engine import rag_engine
    results = rag_engine.search(query=query, condition=condition, top_k=top_k)
    return {
        "query": query,
        "condition": condition,
        "results_count": len(results),
        "results": [
            {
                "chunk_id": r.chunk.chunk_id,
                "doc_name": r.chunk.doc_name,
                "organization": r.chunk.organization,
                "version": r.chunk.version,
                "section": r.chunk.section,
                "page": r.chunk.page,
                "condition": r.chunk.condition,
                "content": r.chunk.content,
                "evidence_level": r.chunk.evidence_level,
                "bm25_score": r.bm25_score,
                "semantic_score": r.semantic_score,
                "hybrid_score": r.hybrid_score,
                "rerank_score": r.rerank_score,
                "evidence_sufficient": r.evidence_sufficient
            }
            for r in results
        ]
    }
