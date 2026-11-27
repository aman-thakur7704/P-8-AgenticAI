import pytest
from app.orchestration.workflow import get_clinical_workflow
from app.pipeline.state import PatientRecordState

def test_langgraph_workflow_safe_path():
    wf = get_clinical_workflow()
    state = PatientRecordState(
        case_id=101,
        case_identifier="TEST-LG-SAFE",
        raw_case_text=(
            "PATIENT: Robert Miller\n"
            "MRN: MRN-10101\n"
            "Age: 55  Sex: Male\n"
            "Admission Date: 2026-03-01  Discharge Date: 2026-03-04\n"
            "Primary Diagnosis: Acute Coronary Syndrome (I21.0)\n"
            "Discharge Medications:\n"
            "Aspirin 81 mg oral daily\n"
            "Atorvastatin 80 mg oral daily\n"
            "Allergies: NKDA\n"
            "Vitals: BP 120/78, HR 68\n"
            "Phone: (555) 432-1098\n"
            "Serum Potassium: 4.1 mEq/L\n"
        )
    )
    result = wf.run_workflow(state, thread_id="test_thread_safe_101")
    assert result.pipeline_status == "PENDING_DOCTOR_SIGN_OFF"
    assert result.safety_checkpoint_passed is True
    assert len(result.diagnoses) > 0
    assert len(result.extracted_medications) == 2
    assert len(result.retrieved_guidelines) > 0
    assert len(result.booked_appointments) > 0
    # Steps: Record Reader, Med Recon, Guidelines, Scheduler, Discharge Mgr, Human Review
    assert len(result.audit_history) >= 5

def test_langgraph_workflow_safety_held_branch():
    wf = get_clinical_workflow()
    state = PatientRecordState(
        case_id=102,
        case_identifier="TEST-LG-HOLD",
        raw_case_text=(
            "PATIENT: Helen Clark\n"
            "MRN: MRN-20202\n"
            "Age: 74  Sex: Female\n"
            "Admission Date: 2026-03-01  Discharge Date: 2026-03-05\n"
            "Primary Diagnosis: Congestive Heart Failure (I50.9)\n"
            "Discharge Medications:\n"
            "Lisinopril 40 mg oral daily\n"
            "Spironolactone 50 mg oral daily\n"
            "Allergies: NKDA\n"
            "Vitals: BP 112/70, HR 74\n"
            "Phone: (555) 876-5432\n"
            "Serum Potassium: 5.6 mEq/L\n"  # Severe active hyperkalemia
        )
    )
    result = wf.run_workflow(state, thread_id="test_thread_hold_102")
    assert result.pipeline_status == "SAFETY_FLAGGED"
    assert result.safety_checkpoint_passed is False
    assert result.has_critical_interactions is True
    # Audit history should contain Safety Checkpoint Enforcement Gate hold step
    gate_steps = [s for s in result.audit_history if "Safety Checkpoint Enforcement" in s.agent_name]
    assert len(gate_steps) > 0
    assert gate_steps[0].status == "CRITICAL_SAFETY_HOLD"

def test_langgraph_checkpointing_persistence():
    wf = get_clinical_workflow()
    thread_id = "test_persistence_thread_103"
    state = PatientRecordState(
        case_id=103,
        case_identifier="TEST-LG-CHECKPOINT",
        raw_case_text="Patient: Test Person\nMRN: MRN-30303\nAdmission Date: 2026-03-01\nDischarge Date: 2026-03-02\nPrimary Diagnosis: Hypertension\nDischarge Medications: Lisinopril 10 mg oral daily\nAllergies: NKDA\nVitals: BP 130/80\nPhone: (555) 000-1111\nPotassium: 4.2"
    )
    res = wf.run_workflow(state, thread_id=thread_id)
    # Check that memory checkpointer recorded state for thread
    cfg = {"configurable": {"thread_id": thread_id}}
    snap = wf.app.get_state(cfg)
    assert snap.values["case_id"] == 103
    assert snap.values["pipeline_status"] in ["PENDING_DOCTOR_SIGN_OFF", "SAFETY_FLAGGED"]
