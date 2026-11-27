import pytest
from app.pipeline.state import PatientRecordState
from app.agents.record_reader_agent import RecordReaderAgent
from app.agents.medication_reconciliation_agent import MedicationReconciliationAgent
from app.agents.guideline_retrieval_agent import GuidelineRetrievalAgent
from app.agents.follow_up_scheduler_agent import FollowUpSchedulerAgent
from app.agents.discharge_manager import DischargeManager

def test_record_reader_agent():
    agent = RecordReaderAgent()
    state = PatientRecordState(
        case_id=1,
        case_identifier="TEST-001",
        raw_case_text=(
            "PATIENT: Johnathan Doe\n"
            "MRN: MRN-88231\n"
            "Age: 68  Sex: Male\n"
            "Admission Date: 2026-03-01  Discharge Date: 2026-03-05\n"
            "Primary Diagnosis: Congestive Heart Failure (I50.9)\n"
            "Procedures: Echocardiogram\n"
            "Discharge Medications:\n"
            "Lisinopril 20 mg oral daily\n"
            "Furosemide 40 mg oral once daily\n"
            "Allergies: NKDA\n"
            "Vitals: BP 124/80, HR 72, SpO2 96%\n"
            "Phone: (555) 234-5678\n"
            "Serum Potassium: 4.4 mEq/L\n"
            "eGFR: 65 mL/min\n"
        )
    )
    result = agent.run(state)
    assert result.patient_name == "Johnathan Doe"
    assert result.patient_mrn == "MRN-88231"
    assert result.age == 68
    assert result.gender == "Male"
    assert len(result.diagnoses) > 0
    assert len(result.extracted_medications) == 2
    assert result.key_labs.get("potassium") == 4.4
    assert len(result.audit_history) == 1
    assert result.audit_history[0].status == "SUCCESS"

def test_medication_reconciliation_agent_interaction_and_schedule():
    agent = MedicationReconciliationAgent()
    state = PatientRecordState(
        case_id=2,
        case_identifier="TEST-002",
        raw_case_text="Patient on Spironolactone and Lisinopril with elevated potassium.",
        key_labs={"potassium": 5.5}
    )
    # Add interacting medications
    from app.models.schemas import MedicationItem
    state.extracted_medications = [
        MedicationItem(name="Lisinopril", dosage="20 mg", frequency="daily", route="Oral"),
        MedicationItem(name="Spironolactone", dosage="25 mg", frequency="daily", route="Oral"),
        MedicationItem(name="Methotrexate", dosage="15 mg", frequency="weekly", route="Oral")
    ]
    result = agent.run(state)
    assert len(result.reconciled_medications) == 3
    assert len(result.flagged_interactions) > 0
    assert result.has_critical_interactions is True
    # Verify weekly schedule preservation for methotrexate
    weekly_slot = result.medication_schedule.get("Weekly / Non-Daily Administration (Special Caution)", [])
    # Check that methotrexate instructions enforce once weekly only
    mtx_item = next(m for m in result.reconciled_medications if "methotrexate" in m.name.lower())
    assert "weekly" in mtx_item.frequency.lower() or "once weekly" in mtx_item.instructions.lower()

def test_guideline_retrieval_agent():
    agent = GuidelineRetrievalAgent()
    state = PatientRecordState(
        case_id=3,
        case_identifier="TEST-003",
        raw_case_text="Acute decompensated Heart Failure HFrEF",
        key_labs={}
    )
    from app.models.schemas import DiagnosisItem
    state.diagnoses = [DiagnosisItem(code="I50.9", description="Congestive Heart Failure", type="Primary")]
    result = agent.run(state)
    assert len(result.retrieved_guidelines) > 0
    assert len(result.red_flag_warnings) > 0
    assert len(result.care_instructions) > 0
    assert "Cardiology" in result.recommended_followup_days

def test_follow_up_scheduler_agent():
    agent = FollowUpSchedulerAgent()
    state = PatientRecordState(
        case_id=4,
        case_identifier="TEST-004",
        recommended_followup_days={"Cardiology": 7, "Primary Care / Internal Medicine": 14}
    )
    result = agent.run(state)
    assert len(result.booked_appointments) >= 2
    assert any(a.specialty == "Cardiology" for a in result.booked_appointments)

def test_discharge_manager_safety_checkpoint():
    agent = DischargeManager()
    state = PatientRecordState(
        case_id=5,
        case_identifier="TEST-005",
        patient_name="Alice Smith",
        patient_mrn="MRN-11223"
    )
    from app.models.schemas import DrugInteraction
    # Seed critical contraindicated interaction
    state.flagged_interactions = [
        DrugInteraction(
            drug_a="Simvastatin",
            drug_b="Clarithromycin",
            severity="CONTRAINDICATED",
            mechanism="CYP3A4 inhibition",
            clinical_risk="Fatal rhabdomyolysis",
            recommended_action="Discontinue Simvastatin",
            alert_level="CRITICAL"
        )
    ]
    result = agent.run(state)
    assert result.safety_checkpoint_passed is False
    assert result.pipeline_status == "SAFETY_FLAGGED"
    assert len(result.discharge_summary_markdown) > 0
    assert len(result.patient_instructions_markdown) > 0
