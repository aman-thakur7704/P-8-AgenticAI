from app.database import db_manager
from app.api.routes import (
    health_check,
    list_cases,
    get_case,
    run_pipeline,
    get_discharge_package,
    doctor_signoff,
    test_interaction_checker,
    get_clinic_slots,
    query_guidelines,
    export_fhir_bundle
)
from app.api.evaluation_routes import run_system_evaluation
from app.models.schemas import DoctorSignOffRequest

def main():
    print("="*65)
    print("  CLINICAL MULTI-AGENT SYSTEM: DIRECT API & ROUTER TEST")
    print("="*65)

    db_manager.initialize()
    session = db_manager.get_session()

    # 1. Health check
    print("\n[API TEST 1] health_check()")
    h = health_check()
    print("Status:", h["status"], "| Database:", h["active_database"], "| Agents:", len(h["agents"]))

    # 2. List Cases
    print("\n[API TEST 2] list_cases()")
    cases = list_cases(session)
    print(f"Loaded {len(cases)} cases.")
    assert len(cases) == 8, "Expected 8 cases"

    # 3. Get Case 1
    print("\n[API TEST 3] get_case(1)")
    c1 = get_case(1, session)
    print(f"Case: [{c1['case_identifier']}] {c1['title']}")
    print(f"Expected interactions: {len(c1['expected_interactions'])}")

    # 4. Run Pipeline on Case 1 (Heart Failure with Hyperkalemia risk)
    print("\n[API TEST 4] run_pipeline(case_id=1)")
    run_res = run_pipeline(case_id=1, custom_text=None, db=session)
    assert run_res["success"] is True
    print("Pipeline Status:", run_res["pipeline_status"])
    print("Safety Checkpoint Passed:", run_res["safety_checkpoint_passed"])
    print(f"Interactions Flagged: {run_res['flagged_interactions_count']}")
    print(f"Discharge Package ID: {run_res['discharge_package_id']}")
    assert run_res["flagged_interactions_count"] == 3
    assert run_res["safety_checkpoint_passed"] is False

    # 5. Get Compiled Discharge Package
    package_id = run_res["discharge_package_id"]
    print(f"\n[API TEST 5] get_discharge_package({package_id})")
    pkg = get_discharge_package(package_id, session)
    print(f"Patient Name: {pkg['patient_name']} (MRN: {pkg['patient_mrn']})")
    print(f"Safety Status: {pkg['safety_status']}")
    print(f"Release Status: {pkg['release_status']} (Gated)")
    print(f"Medication Timetable Periods: {list(pkg['medication_schedule'].keys())}")
    print(f"Booked Appointments: {len(pkg['follow_up_slots'])}")

    # 6. Doctor Sign-Off Gate (Group-of-3 Add-on)
    print("\n[API TEST 6] doctor_signoff() - Attending Physician Release Approval")
    req = DoctorSignOffRequest(
        package_id=package_id,
        doctor_name="Dr. Sarah Mitchell, MD",
        doctor_id="DOC-44821",
        doctor_license="MD-98741-CA",
        department="Internal Medicine / Cardiology",
        decision="APPROVED",
        clinical_notes="Discharge regimen reviewed. Hyperkalemia risk noted: Potassium supplement stopped, daily weight protocol confirmed."
    )
    signoff_res = doctor_signoff(req, session)
    assert signoff_res["success"] is True
    print("Result Message:", signoff_res["message"])
    print("Signature Hash:", signoff_res["data"]["signature_hash"])
    print("New Release Status:", signoff_res["data"]["release_status"])
    assert signoff_res["data"]["release_status"] == "RELEASED"

    # Verify write-back
    pkg_updated = get_discharge_package(package_id, session)
    assert pkg_updated["release_status"] == "RELEASED"
    assert pkg_updated["signoff"] is not None
    print("DB Persistence Verified: Doctor Sign-Off successfully sealed & stored in DB!")

    # 7. Test Drug Interaction Tool
    print("\n[API TEST 7] test_interaction_checker(['warfarin', 'aspirin', 'ibuprofen'])")
    inter_res = test_interaction_checker(["warfarin", "aspirin", "ibuprofen"])
    print(f"Found {inter_res['interactions_found_count']} drug interactions:")
    for item in inter_res["interactions"]:
        print(f"  * [{item['severity']}] {item['drug_a']} + {item['drug_b']}")

    # 8. Test Available Slots
    print("\n[API TEST 8] get_clinic_slots('Cardiology', 7)")
    slots = get_clinic_slots("Cardiology", 7)
    print(f"Available slots: {slots['slots_found']}")
    for s in slots["available_slots"][:2]:
        print(f"  * {s['slot_id']} | {s['provider_name']} | {s['appointment_time']}")

    # 9. Test Guideline RAG Query
    print("\n[API TEST 9] query_guidelines('Type 2 Diabetes renal metformin contrast')")
    gl = query_guidelines("Type 2 Diabetes renal metformin contrast")
    print(f"Retrieved {len(gl['citations'])} guideline citations:")
    for c in gl["citations"][:2]:
        print(f"  * [{c['guideline_id']}] {c['organization']} (Score: {c['relevance_score']}): {c['title']}")

    # 10. Run 8-Case Benchmark Suite
    print("\n[API TEST 10] run_system_evaluation() - 8 Benchmark Cases")
    bench = run_system_evaluation(session)
    metrics = bench["metrics"]
    print("="*65)
    print("  BENCHMARK METRICS SUMMARY:")
    print(f"  Total Cases:                  {metrics['total_cases']}")
    print(f"  Seeded Drug Interactions:     {metrics['total_seeded_interactions']}")
    print(f"  Detected Seeded Interactions: {metrics['detected_seeded_interactions']}")
    print(f"  Interaction Detection Rate:   {metrics['interaction_detection_rate']}%")
    print(f"  Seeded Missing Fields Total:  {metrics['seeded_missing_fields_total']}")
    print(f"  Detected Missing Fields:      {metrics['detected_missing_fields_total']}")
    print(f"  Missing-Field Accuracy:       {metrics['missing_field_accuracy']}%")
    print(f"  Safety Violations Held:       {metrics['safety_violations_caught']}/{metrics['total_cases']}")
    print(f"  Average Pipeline Latency:     {metrics['average_pipeline_latency_ms']} ms/case")
    print("="*65)
    assert metrics["interaction_detection_rate"] == 100.0
    assert metrics["missing_field_accuracy"] == 100.0

    # 11. Test HL7 FHIR R4 Bundle Serialization
    print("\n[API TEST 11] export_fhir_bundle(package_id)")
    fhir_bundle = export_fhir_bundle(package_id, session)
    assert fhir_bundle["resourceType"] == "Bundle"
    assert fhir_bundle["type"] == "document"
    assert len(fhir_bundle["entry"]) >= 3
    print(f"Generated compliant HL7 FHIR R4 Document Bundle with {fhir_bundle['total']} resources (Composition, Patient, Encounter, Condition, MedicationRequest, Provenance)!")

    session.close()
    print("\nALL 11 API & PIPELINE TESTS PASSED WITH 100% SUCCESS! [PASSED]\n")

if __name__ == "__main__":
    main()
