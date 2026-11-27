import pytest
from app.mcp_servers.mcp_client import mcp_client

def test_mcp_medication_safety_server():
    # 1. Drug Interaction Check
    interactions = mcp_client.check_drug_interactions(
        medications=["Warfarin", "Aspirin"],
        labs={"inr": 2.8}
    )
    assert len(interactions) > 0
    assert any("warfarin" in i["drug_a"].lower() or "warfarin" in i["drug_b"].lower() for i in interactions)

    # 2. Maximum Dosage Verification
    safe_dose = mcp_client.verify_maximum_dosage("Lisinopril", "20 mg", "daily")
    assert safe_dose["is_safe"] is True

    unsafe_dose = mcp_client.verify_maximum_dosage("Lisinopril", "80 mg", "daily")
    assert unsafe_dose["is_safe"] is False
    assert len(unsafe_dose["safety_alerts"]) > 0

    # 3. Methotrexate weekly vs daily check
    mtx_daily = mcp_client.verify_maximum_dosage("Methotrexate", "15 mg", "daily")
    assert mtx_daily["is_safe"] is False

    # 4. Drug-Lab Contraindications
    lab_contra = mcp_client.check_drug_lab_contraindications(
        medications=["Metformin"],
        egfr=22.0
    )
    assert len(lab_contra) > 0

def test_mcp_guideline_rag_server():
    citations = mcp_client.retrieve_guidelines(query="fluid retention daily weights", condition="Congestive Heart Failure")
    assert len(citations) > 0
    assert any("heart failure" in c["title"].lower() for c in citations)

    red_flags = mcp_client.get_disease_red_flags("Congestive Heart Failure")
    assert len(red_flags) > 0

    dietary = mcp_client.get_dietary_guidance("Congestive Heart Failure")
    assert len(dietary) > 0

def test_mcp_scheduling_server():
    slots = mcp_client.get_available_slots("Cardiology", target_days=7)
    assert len(slots) > 0
    chosen_slot_id = slots[0]["slot_id"]

    booking = mcp_client.book_appointment_slot(
        specialty="Cardiology",
        target_days=7,
        patient_name="Test Patient"
    )
    assert booking["status"] == "CONFIRMED"
    assert booking["is_simulated"] is True

    # Cancellation test
    booked_id = booking["slot"]["slot_id"]
    cancel_res = mcp_client.cancel_appointment_slot(booked_id)
    assert cancel_res["status"] == "CANCELLED_SUCCESSFULLY"

def test_mcp_fhir_server():
    mock_pkg = {
        "id": 999,
        "patient_mrn": "MRN-FHIR-01",
        "patient_name": "Test FHIR Patient",
        "created_at": "2026-03-01T10:00:00",
        "diagnoses": [{"code": "I50.9", "description": "Heart Failure", "type": "Primary"}],
        "medication_schedule": {"Morning (08:00 AM)": [{"name": "Lisinopril", "dosage": "10 mg", "frequency": "daily"}]},
        "follow_up_slots": [{"specialty": "Cardiology", "provider_name": "Dr. Vance", "clinic_location": "Heart Center", "appointment_time": "2026-03-10"}]
    }
    bundle = mcp_client.export_fhir_bundle(mock_pkg)
    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "document"

    validation = mcp_client.validate_fhir_resource(bundle)
    assert validation["valid"] is True
