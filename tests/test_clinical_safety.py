import pytest
from sqlalchemy import select
from app.database import db_manager
from app.models.sql_models import CaseFile, DischargePackage, PipelineRun, DoctorSignOff, User
from app.models.schemas import DoctorSignOffRequest
from app.pipeline.coordinator import pipeline_coordinator
from app.guardrails.clinical_guardrails import clinical_guardrails, ClinicalGuardrailError
from app.tools.interaction_check_tool import InteractionCheckTool

@pytest.fixture(scope="module")
def db_session():
    db_manager.initialize()
    session = db_manager.get_session()
    yield session
    session.close()

def test_safety_flagged_package_ordinary_approval_blocked(db_session):
    # Create a synthetic flagged package
    p_run = PipelineRun(case_id=1, status="SAFETY_FLAGGED")
    db_session.add(p_run)
    db_session.commit()
    db_session.refresh(p_run)

    pkg = DischargePackage(
        pipeline_run_id=p_run.id,
        case_id=1,
        summary_text="Flagged summary",
        safety_status="CRITICAL_WARNING",
        release_status="SAFETY_FLAGGED"
    )
    db_session.add(pkg)
    db_session.commit()
    db_session.refresh(pkg)

    # Attempt ordinary approval without clinical override justification
    req = DoctorSignOffRequest(
        package_id=pkg.id,
        doctor_id="DOC-44821",
        doctor_name="Dr. Sarah Mitchell, MD",
        doctor_license="MD-98741-CA",
        decision="APPROVED",
        clinical_notes="Ordinary approval note",
        clinical_override_reason=None  # MISSING OVERRIDE!
    )

    # Must raise ValueError
    with pytest.raises(ValueError) as excinfo:
        pipeline_coordinator.sign_off_package(req, db_session)
    assert "CLINICAL SAFETY GATE VIOLATION" in str(excinfo.value)
    assert "ordinary approval is prohibited" in str(excinfo.value).lower() or "override" in str(excinfo.value).lower()

def test_safety_flagged_package_approval_allowed_with_override(db_session):
    p_run = PipelineRun(case_id=1, status="SAFETY_FLAGGED")
    db_session.add(p_run)
    db_session.commit()
    db_session.refresh(p_run)

    pkg = DischargePackage(
        pipeline_run_id=p_run.id,
        case_id=1,
        summary_text="Flagged summary",
        safety_status="CRITICAL_WARNING",
        release_status="SAFETY_FLAGGED"
    )
    db_session.add(pkg)
    db_session.commit()
    db_session.refresh(pkg)

    # Attempt approval WITH clinical override justification
    req = DoctorSignOffRequest(
        package_id=pkg.id,
        doctor_id="DOC-44821",
        doctor_name="Dr. Sarah Mitchell, MD",
        doctor_license="MD-98741-CA",
        decision="APPROVED",
        clinical_notes="Reviewed interaction risk.",
        clinical_override_reason="Benefit outweighs risk: ICU telemetry and daily serum electrolyte monitoring ordered."
    )

    result = pipeline_coordinator.sign_off_package(req, db_session)
    assert result["release_status"] == "RELEASED_WITH_OVERRIDE"
    assert "AUDIT-SIG-" in result["signature_hash"]
    assert result["override_reason"] is not None

def test_daily_vs_weekly_methotrexate_enforcement():
    # Weekly methotrexate is safe
    alerts_weekly = clinical_guardrails.check_dosage_safety("Methotrexate", "15 mg", "weekly")
    assert len(alerts_weekly) == 0

    # Daily methotrexate is a fatal medical error
    alerts_daily = clinical_guardrails.check_dosage_safety("Methotrexate", "15 mg", "daily")
    assert len(alerts_daily) > 0
    assert any("FATAL" in a or "ONCE WEEKLY ONLY" in a for a in alerts_daily)

def test_drug_lab_active_hyperkalemia_screening():
    tool = InteractionCheckTool()
    # Serum Potassium >= 5.2 with Spironolactone and Lisinopril
    interactions = tool.check_medication_list(
        medications=["Lisinopril", "Spironolactone"],
        labs={"potassium": 5.4}
    )
    assert len(interactions) > 0
    assert any(i.severity == "CONTRAINDICATED" for i in interactions)
    assert any("potassium" in i.clinical_risk.lower() or "hyperkalemia" in i.clinical_risk.lower() for i in interactions)

def test_metformin_renal_contraindication():
    tool = InteractionCheckTool()
    interactions = tool.check_medication_list(
        medications=["Metformin"],
        labs={"egfr": 24.0}
    )
    assert len(interactions) > 0
    assert any("lactic acidosis" in i.clinical_risk.lower() for i in interactions)
