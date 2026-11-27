import pytest
from app.services.fhir_service import fhir_service

def test_fhir_r4_discharge_bundle_generation():
    mock_package_data = {
        "id": 105,
        "patient_mrn": "MRN-FHIR-TEST",
        "patient_name": "Eleanor Rigby",
        "created_at": "2026-03-01T12:00:00",
        "release_status": "RELEASED",
        "diagnoses": [
            {"code": "I50.9", "description": "Congestive Heart Failure", "type": "Primary"}
        ],
        "medication_schedule": {
            "Morning (08:00 AM)": [
                {"name": "Lisinopril", "dosage": "20 mg", "frequency": "daily", "instructions": "Take with water"}
            ]
        },
        "follow_up_slots": [
            {
                "specialty": "Cardiology",
                "provider_name": "Dr. Vance",
                "clinic_location": "Heart Center",
                "appointment_time": "2026-03-08 09:30 AM"
            }
        ],
        "signoff": {
            "doctor_name": "Dr. Sarah Mitchell, MD",
            "doctor_license": "MD-98741-CA",
            "signed_at": "2026-03-01T14:30:00"
        }
    }

    bundle = fhir_service.create_discharge_document_bundle(mock_package_data)

    # 1. Bundle Structural Checks
    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "document"
    assert "timestamp" in bundle
    assert len(bundle["entry"]) >= 4

    # 2. Composition (First Entry) Validation
    comp_entry = bundle["entry"][0]["resource"]
    assert comp_entry["resourceType"] == "Composition"
    assert comp_entry["status"] == "final"
    assert "subject" in comp_entry
    assert comp_entry["type"]["coding"][0]["code"] == "18842-5"
    assert "text" in comp_entry
    assert "<div xmlns=\"http://www.w3.org/1999/xhtml\">" in comp_entry["text"]["div"]

    # 3. Patient Resource Validation
    patient_entry = next((e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Patient"), None)
    assert patient_entry is not None
    assert patient_entry["identifier"][0]["value"] == "MRN-FHIR-TEST"

    # 4. MedicationRequest Validation
    med_entries = [e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "MedicationRequest"]
    assert len(med_entries) > 0
    assert med_entries[0]["status"] == "active"
    assert med_entries[0]["intent"] == "order"

    # 5. Provenance Validation
    prov_entry = next((e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Provenance"), None)
    assert prov_entry is not None
    assert prov_entry["agent"][0]["who"]["display"] == "Dr. Sarah Mitchell, MD"
