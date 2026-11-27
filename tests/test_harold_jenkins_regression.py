"""
Comprehensive Regression Test Suite for Harold Jenkins Clinical Case and Safety Policy Enforcement.
Verifies all clinical accuracy, scheduling, RAG guideline filtering, interaction grading,
and physician governance policies.
Strictly zero emojis across all code, strings, and assertions.
"""

import pytest
from app.pipeline.state import PatientRecordState
from app.agents.record_reader_agent import RecordReaderAgent
from app.agents.medication_reconciliation_agent import MedicationReconciliationAgent
from app.agents.guideline_retrieval_agent import GuidelineRetrievalAgent
from app.agents.follow_up_scheduler_agent import FollowUpSchedulerAgent
from app.agents.discharge_manager import DischargeManager
from app.tools.interaction_check_tool import InteractionCheckTool
from app.tools.guideline_rag_tool import GuidelineRAGTool
from app.tools.availability_tool import AvailabilityTool

HAROLD_JENKINS_RECORD = """
PATIENT DISCHARGE SUMMARY RECORD
Patient Name: Harold Jenkins
MRN: MRN-394821
Age: 68
Sex: Male
DOB: 1958-04-12
Phone: (555) 234-5678
Admission Date: 2026-11-14
Discharge Date: 2026-11-20
Attending: Dr. Sarah Mitchell, MD

Allergies: NKDA (No Known Drug Allergies)

Final Diagnoses:
- Congestive Heart Failure, Acute decompensation (I50.9)
- Hypertension, essential (I10)
- Chronic Kidney Disease, Stage 2 (N18.2)

Hospital Course:
The patient is a 68-year-old male with known ischemic cardiomyopathy and reduced ejection fraction (LVEF 30%) who presented with a 4-day history of worsening orthopnea, paroxysmal nocturnal dyspnea, and 3+ bilateral lower extremity edema following dietary indiscretion. Inpatient intravenous diuresis was instituted with IV Furosemide resulting in 5.2 kg net fluid loss. Transitioned to oral diuretic regimen with resolution of resting dyspnea and trace peripheral edema.

Procedures Performed:
- Transthoracic Echocardiogram (LVEF 32%, mild mitral regurgitation)
- Diagnostic Thoracentesis (transudative pleural effusion)

Discharge Vitals:
BP: 118/74 mmHg, Heart Rate: 68 bpm regular, Resp Rate: 16/min, Temp: 98.4 F, SpO2: 97% on ambient room air. Weight: 78.4 kg.

Discharge Medications:
- Lisinopril 20 mg oral once daily
- Spironolactone 25 mg oral once daily
- Potassium Chloride 20 mEq oral once daily
- Furosemide 40 mg oral twice daily
- Carvedilol 12.5 mg oral twice daily

Follow-up Instructions:
Follow strict low sodium diet (<2000 mg daily). Record daily morning weight. Report weight gain of >3 lbs in 24 hours.
"""


def test_harold_jenkins_record_reader_accuracy():
    """Verify RecordReader correctly parses Harold Jenkins with no false missing allergies."""
    agent = RecordReaderAgent()
    state = PatientRecordState(case_id=1, case_identifier="CASE-HJ-01", raw_case_text=HAROLD_JENKINS_RECORD)
    state = agent.run(state)

    # 1. Demographics & Attending
    assert state.patient_name == "Harold Jenkins"
    assert state.patient_mrn == "MRN-394821"
    assert state.age == 68
    assert state.gender == "Male"
    assert state.admission_date == "2026-11-14"
    assert state.discharge_date == "2026-11-20"
    assert state.attending_physician == "Dr. Sarah Mitchell, MD"

    # 2. Allergies documentation (Negative documentation, not missing)
    assert len(state.allergies) == 1
    assert "NKDA" in state.allergies[0]
    assert "Allergies Documentation" not in state.missing_fields

    # 3. Diagnoses
    diag_descs = [d.description.lower() for d in state.diagnoses]
    assert any("heart failure" in d for d in diag_descs)
    assert any("hypertension" in d for d in diag_descs)
    assert any("chronic kidney" in d for d in diag_descs)

    # 4. Procedures
    assert len(state.procedures) >= 2
    proc_names = [p.name.lower() for p in state.procedures]
    assert any("echocardiogram" in p for p in proc_names)
    assert any("thoracentesis" in p for p in proc_names)

    # 5. Vitals
    assert state.vitals.get("bp") == "118/74"
    assert state.vitals.get("heart_rate") == 68
    assert state.vitals.get("respiratory_rate") == 16
    assert state.vitals.get("spo2") == 97
    assert state.vitals.get("weight") == 78.4

    # 6. Preserved Original Follow-up Instructions
    assert "low sodium diet" in state.original_followup_instructions.lower()
    assert "morning weight" in state.original_followup_instructions.lower()

    # 7. Zero false missing fields
    assert len(state.missing_fields) == 0


def test_harold_jenkins_medication_scheduling_preservation():
    """Verify twice-daily medications have two distinct doses and once-daily has one dose."""
    reader = RecordReaderAgent()
    med_agent = MedicationReconciliationAgent()

    state = PatientRecordState(case_id=1, case_identifier="CASE-HJ-01", raw_case_text=HAROLD_JENKINS_RECORD)
    state = reader.run(state)
    state = med_agent.run(state)

    sched = state.medication_schedule
    morning_meds = sched.get("Morning (08:00 AM)", [])
    evening_meds = sched.get("Evening / Dinner (06:30 PM)", [])

    morning_names = [m["name"].lower() for m in morning_meds]
    evening_names = [m["name"].lower() for m in evening_meds]

    # Twice-daily Furosemide must appear in Morning and Evening
    assert any("furosemide" in n for n in morning_names)
    assert any("furosemide" in n for n in evening_names)

    # Twice-daily Carvedilol must appear in Morning and Evening
    assert any("carvedilol" in n for n in morning_names)
    assert any("carvedilol" in n for n in evening_names)

    # Once-daily Lisinopril must appear in Morning only, NEVER duplicated in Evening
    assert any("lisinopril" in n for n in morning_names)
    assert not any("lisinopril" in n for n in evening_names)

    # Once-daily Spironolactone must appear in Morning only
    assert any("spironolactone" in n for n in morning_names)
    assert not any("spironolactone" in n for n in evening_names)

    # Once-daily Potassium Chloride must appear in Morning only
    assert any("potassium chloride" in n for n in morning_names)
    assert not any("potassium chloride" in n for n in evening_names)

    # Verify dose slots labels
    furosemide_morning = [m for m in morning_meds if "furosemide" in m["name"].lower()][0]
    furosemide_evening = [m for m in evening_meds if "furosemide" in m["name"].lower()][0]
    assert "Dose 1" in furosemide_morning["dose_slot"]
    assert "Dose 2" in furosemide_evening["dose_slot"]


def test_harold_jenkins_pharmacology_interaction_classification():
    """Verify Lisinopril+Spironolactone is MODERATE/WARNING (GDMT) and Spironolactone+KCl is monitored without false contraindication."""
    tool = InteractionCheckTool()
    meds = [
        "Lisinopril 20 mg oral once daily",
        "Spironolactone 25 mg oral once daily",
        "Potassium Chloride 20 mEq oral once daily",
        "Furosemide 40 mg oral twice daily",
        "Carvedilol 12.5 mg oral twice daily"
    ]
    interactions = tool.check_medication_list(meds, labs={})

    # None of Harold's routine inpatient discharge combinations should be CONTRAINDICATED without documented severe hyperkalemia
    for i in interactions:
        assert i.severity != "CONTRAINDICATED", f"Unexpected contraindication: {i.drug_a} + {i.drug_b}"

    # Lisinopril + Spironolactone must be MODERATE
    l_s = [i for i in interactions if "lisinopril" in i.drug_a.lower() and "spironolactone" in i.drug_b.lower() or "spironolactone" in i.drug_a.lower() and "lisinopril" in i.drug_b.lower()]
    assert len(l_s) > 0
    assert l_s[0].severity == "MODERATE"
    assert "GDMT" in l_s[0].mechanism or "GDMT" in l_s[0].recommended_action

    # Incomplete lab alert must be generated because serum potassium is not documented
    missing_lab_alerts = [i for i in interactions if "missing" in i.drug_b.lower() or "not documented" in i.drug_b.lower()]
    assert len(missing_lab_alerts) > 0
    assert "incomplete" in missing_lab_alerts[0].clinical_risk.lower()


def test_harold_jenkins_guideline_diagnosis_aware_filtering():
    """Verify guideline agent retrieves Heart Failure and CKD guidelines, and NEVER retrieves COPD."""
    reader = RecordReaderAgent()
    guide_agent = GuidelineRetrievalAgent()

    state = PatientRecordState(case_id=1, case_identifier="CASE-HJ-01", raw_case_text=HAROLD_JENKINS_RECORD)
    state = reader.run(state)
    state = guide_agent.run(state)

    retrieved_ids = [g.guideline_id for g in state.retrieved_guidelines]

    # Must contain Heart Failure
    assert "GL-HF-2023" in retrieved_ids

    # Must contain CKD or HTN
    assert any(gid in ["GL-CKD-KDIGO-2024", "GL-HTN-ACC-2023"] for gid in retrieved_ids)

    # Strictly MUST NOT retrieve COPD
    assert "GL-COPD-2024" not in retrieved_ids


def test_harold_jenkins_discharge_summary_all_12_sections():
    """Verify DischargeManager generates all 12 clinical sections with full markdown text."""
    reader = RecordReaderAgent()
    med_agent = MedicationReconciliationAgent()
    guide_agent = GuidelineRetrievalAgent()
    sched_agent = FollowUpSchedulerAgent()
    disch_agent = DischargeManager()

    state = PatientRecordState(case_id=1, case_identifier="CASE-HJ-01", raw_case_text=HAROLD_JENKINS_RECORD)
    state = reader.run(state)
    state = med_agent.run(state)
    state = guide_agent.run(state)
    state = sched_agent.run(state)
    state = disch_agent.run(state)

    md = state.discharge_summary_markdown
    assert len(md) > 500

    # Verify all 12 section headers
    assert "## 1. PATIENT DEMOGRAPHICS AND CLINICAL OVERVIEW" in md
    assert "## 2. ADMISSION AND DISCHARGE DATES" in md
    assert "## 3. CLINICAL DIAGNOSES" in md
    assert "## 4. HOSPITAL COURSE AND CLINICAL NARRATIVE" in md
    assert "## 5. INPATIENT PROCEDURES AND INTERVENTIONS PERFORMED" in md
    assert "## 6. DISCHARGE VITAL SIGNS AND HEMODYNAMIC STABILITY" in md
    assert "## 7. RECONCILED DISCHARGE MEDICATION SCHEDULE" in md
    assert "## 8. MEDICATION SAFETY FINDINGS AND PHARMACOLOGICAL INTERACTIONS" in md
    assert "## 9. FOLLOW-UP INSTRUCTIONS AND OUTPATIENT CONTINUITY OF CARE" in md
    assert "## 10. DOCUMENTATION COMPLETENESS STATUS" in md
    assert "## 11. EVIDENCE REFERENCES AND CLINICAL PRACTICE GUIDELINES" in md
    assert "## 12. PHYSICIAN HUMAN REVIEW STATUS AND RELEASE GOVERNANCE" in md

    # Verify original instructions in follow-up
    assert "strict low sodium diet" in md.lower()
    assert "morning weight" in md.lower()

    # Verify appointments labeled as simulated
    assert "SIMULATED" in md


def test_additional_clinical_scenario_penicillin_allergy():
    """Scenario A: Documented Penicillin allergy + prescribed Amoxicillin/Clavulanate triggers CONTRAINDICATED alert."""
    tool = InteractionCheckTool()
    meds = ["Amoxicillin-Clavulanate 875 mg oral twice daily", "Lisinopril 10 mg oral daily"]
    allergies = ["Penicillin (severe hives and swelling)"]

    interactions = tool.check_medication_list(meds, allergies=allergies)
    contraindicated = [i for i in interactions if i.severity == "CONTRAINDICATED"]

    assert len(contraindicated) > 0
    assert "penicillin" in contraindicated[0].drug_b.lower()
    assert contraindicated[0].alert_level == "CRITICAL"


def test_additional_clinical_scenario_apixaban_nsaid_contraindication():
    """Scenario B: Apixaban + Ibuprofen co-prescription triggers CONTRAINDICATED bleeding risk."""
    tool = InteractionCheckTool()
    meds = ["Apixaban 5 mg oral twice daily", "Ibuprofen 600 mg oral three times daily"]

    interactions = tool.check_medication_list(meds)
    contraindicated = [i for i in interactions if i.severity == "CONTRAINDICATED"]

    assert len(contraindicated) > 0
    assert "bleeding" in contraindicated[0].clinical_risk.lower()
    assert contraindicated[0].alert_level == "CRITICAL"


def test_additional_clinical_scenario_active_hyperkalemia_contraindication():
    """Scenario C: Confirmed serum potassium >= 5.2 mEq/L triggers CONTRAINDICATED for potassium-elevating drugs."""
    tool = InteractionCheckTool()
    meds = ["Spironolactone 25 mg oral daily", "Lisinopril 20 mg oral daily"]
    labs = {"potassium": 5.6}

    interactions = tool.check_medication_list(meds, labs=labs)
    contraindicated = [i for i in interactions if i.severity == "CONTRAINDICATED"]

    assert len(contraindicated) > 0
    assert any("5.6" in i.drug_b for i in contraindicated)
    assert any("hyperkalemia" in i.drug_b.lower() for i in contraindicated)


def test_additional_clinical_scenario_methotrexate_weekly_only():
    """Scenario D: Methotrexate is scheduled in weekly slot, never in daily rotation."""
    med_agent = MedicationReconciliationAgent()
    from app.models.schemas import MedicationItem

    state = PatientRecordState(case_id=2, case_identifier="CASE-RA-01", raw_case_text="Rheumatoid Arthritis")
    state.extracted_medications = [
        MedicationItem(name="Methotrexate", dosage="15 mg", route="Oral", frequency="once weekly"),
        MedicationItem(name="Folic Acid", dosage="1 mg", route="Oral", frequency="daily")
    ]
    state = med_agent.run(state)

    sched = state.medication_schedule
    weekly_slot = sched.get("Weekly / Non-Daily Administration", [])
    morning_slot = sched.get("Morning (08:00 AM)", [])

    # Methotrexate must appear in Weekly administration only
    assert any("methotrexate" in m["name"].lower() for m in weekly_slot)
    assert not any("methotrexate" in m["name"].lower() for m in morning_slot)


def test_additional_clinical_scenario_safety_hold_blocks_unauthorized_release(tmp_path):
    """Scenario E: Packages with critical safety contraindications require authenticated clinical override justification."""
    from app.pipeline.coordinator import PipelineCoordinator
    from app.models.schemas import DoctorSignOffRequest
    from app.models.sql_models import DischargePackage, PipelineRun, CaseFile
    from app.database import Base
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(f"sqlite:///{tmp_path}/test_db.db")
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()

    coordinator = PipelineCoordinator()

    # Create dummy case, run, and flagged package
    case = CaseFile(case_identifier="CASE-TEST-FLAGGED", title="Test Patient", primary_condition="Testing", raw_text="Test")
    db.add(case)
    db.commit()

    run = PipelineRun(case_id=case.id, status="SAFETY_FLAGGED")
    db.add(run)
    db.commit()

    pkg = DischargePackage(
        pipeline_run_id=run.id,
        case_id=case.id,
        patient_name="Test Patient",
        summary_text="Clinical summary",
        safety_status="CRITICAL_WARNING",
        release_status="SAFETY_FLAGGED"
    )
    db.add(pkg)
    db.commit()

    # Attempt to sign off without override reason must be blocked
    req_invalid = DoctorSignOffRequest(package_id=pkg.id, doctor_name="Dr. Smith", decision="APPROVED", clinical_override_reason=None)
    with pytest.raises(ValueError) as excinfo:
        coordinator.sign_off_package(req_invalid, db)
    assert "CLINICAL SAFETY GATE VIOLATION" in str(excinfo.value)

    # Attempt to sign off with short justification must be blocked
    req_too_short = DoctorSignOffRequest(package_id=pkg.id, doctor_name="Dr. Smith", decision="APPROVED", clinical_override_reason="Too short")
    with pytest.raises(ValueError) as excinfo2:
        coordinator.sign_off_package(req_too_short, db)
    assert "CLINICAL SAFETY GATE VIOLATION" in str(excinfo2.value)

    # Valid override reason succeeds and status becomes RELEASED_WITH_OVERRIDE
    req_valid = DoctorSignOffRequest(
        package_id=pkg.id,
        doctor_name="Dr. Mitchell",
        decision="APPROVED",
        clinical_override_reason="Benefit outweighs risk; telemetry continuous monitoring and morning potassium order confirmed."
    )
    result = coordinator.sign_off_package(req_valid, db)
    assert result["release_status"] == "RELEASED_WITH_OVERRIDE"
    assert "AUDIT-SIG-" in result["signature_hash"]
