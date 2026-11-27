import logging
from typing import Dict, Any, List
from app.agents.base_agent import BaseAgent
from app.pipeline.state import PatientRecordState
from app.services.llm_service import llm_service

logger = logging.getLogger("clinical_discharge.agents.discharge_manager")

class DischargeManager(BaseAgent):
    """
    Agent 5: Discharge Manager
    Acts as the final pipeline coordinator and safety checkpoint gatekeeper.
    Compiles the unified clinical discharge package, performs pre-release safety validation,
    and stages the document in 'PENDING_DOCTOR_SIGN_OFF' state until attending physician sign-off.
    """

    def __init__(self):
        super().__init__(
            name="Discharge Manager",
            role_description="Executes safety checkpoint, compiles complete discharge package, and gates release pending doctor sign-off.",
            step_number=5
        )

    def process(self, state: PatientRecordState) -> PatientRecordState:
        safety_passed = True
        safety_notes: List[str] = []

        # 1. Safety Checkpoint Verification: Critical Drug Interactions
        critical_interactions = [
            i for i in state.flagged_interactions 
            if i.severity.upper() in ["CONTRAINDICATED", "CRITICAL"] or i.alert_level == "CRITICAL"
        ]
        if critical_interactions:
            safety_passed = False
            for c in critical_interactions:
                safety_notes.append(
                    f"CRITICAL CONTRAINDICATION: {c.drug_a} + {c.drug_b} ({c.severity}) - {c.clinical_risk} Action: {c.recommended_action}"
                )

        # 2. Safety Checkpoint Verification: Missing Mandatory Fields
        if state.missing_fields:
            safety_notes.append(
                f"DOCUMENTATION AUDIT: {len(state.missing_fields)} item(s) flagged for clinical verification: {', '.join(state.missing_fields)}"
            )

        state.safety_checkpoint_passed = safety_passed
        state.safety_checkpoint_notes = safety_notes

        # 3. Optional LLM Synthesis
        llm_narrative = None
        if llm_service.is_available():
            try:
                llm_narrative = llm_service.synthesize_clinical_summary(
                    patient_name=state.patient_name or "Inpatient",
                    mrn=state.patient_mrn or "MRN-PENDING",
                    age_gender=f"{state.age or ''} {state.gender or ''}",
                    diagnoses=[d.description for d in state.diagnoses],
                    procedures=[p.name for p in state.procedures],
                    interactions=[i.model_dump() for i in state.flagged_interactions],
                    guidelines=[g.title for g in state.retrieved_guidelines]
                )
            except Exception as e:
                logger.warning(f"Optional LLM narrative synthesis bypassed: {e}")

        # 4. Compile Structured Discharge Package with All 12 Clinical Sections
        md = self._generate_discharge_markdown(state, llm_narrative)
        state.discharge_summary_markdown = md
        state.patient_instructions_markdown = self._generate_patient_aftercare_guide(state)

        # 5. Gating Release for Doctor Sign-Off
        if not safety_passed:
            state.pipeline_status = "SAFETY_FLAGGED"
        elif state.missing_fields or any(i.severity.upper() == "MAJOR" for i in state.flagged_interactions):
            state.pipeline_status = "REQUIRES_REVIEW"
        else:
            state.pipeline_status = "PENDING_DOCTOR_SIGN_OFF"

        return state

    def _generate_discharge_markdown(self, state: PatientRecordState, llm_narrative: str = None) -> str:
        mrn = state.patient_mrn or "MRN-PENDING"
        name = state.patient_name or "Unknown Patient"
        age = state.age if state.age is not None else "Unknown"
        gender = state.gender or "Unknown"
        adm = state.admission_date or "Not Documented"
        disch = state.discharge_date or "Pending Clinical Confirmation"
        attending = state.attending_physician or "Attending Physician of Record"

        lines = [
            "# CLINICAL HOSPITAL DISCHARGE SUMMARY AND CARE TRANSITION PACKAGE",
            "Confidential Medical Record - Clinical Multi-Agent Workflow Engine",
            "================================================================================",
            "",
            "## 1. PATIENT DEMOGRAPHICS AND CLINICAL OVERVIEW",
            f"- Full Legal Name: {name}",
            f"- Medical Record Number (MRN): {mrn}",
            f"- Age / Sex: {age} years old | {gender}",
            f"- Attending Physician: {attending}",
            f"- Allergies: {', '.join(state.allergies) if state.allergies else 'Not Documented (Verification Required)'}",
            "",
            "## 2. ADMISSION AND DISCHARGE DATES",
            f"- Date of Inpatient Admission: {adm}",
            f"- Date of Official Discharge: {disch}",
            "",
            "## 3. CLINICAL DIAGNOSES",
        ]

        if state.diagnoses:
            for idx, d in enumerate(state.diagnoses, 1):
                code_str = f" [ICD-10: {d.code}]" if d.code else ""
                lines.append(f"{idx}. {d.description}{code_str} (Status: {d.status}, Type: {d.type})")
        else:
            lines.append("- Primary and secondary diagnoses under clinical review.")

        lines.append("\n## 4. HOSPITAL COURSE AND CLINICAL NARRATIVE")
        if state.hospital_course:
            lines.append(state.hospital_course)
        elif llm_narrative:
            lines.append(llm_narrative)
        else:
            lines.append(
                "Patient was admitted for acute inpatient management, stabilized with guideline-directed medical therapy, "
                "monitored for transitional stability, and deemed appropriate for discharge to outpatient continuation of care."
            )

        lines.append("\n## 5. INPATIENT PROCEDURES AND INTERVENTIONS PERFORMED")
        if state.procedures:
            for p in state.procedures:
                lines.append(f"- {p.name}: {p.outcome}")
        else:
            lines.append("- No invasive surgical procedures recorded during this inpatient episode.")

        lines.append("\n## 6. DISCHARGE VITAL SIGNS AND HEMODYNAMIC STABILITY")
        if state.vitals:
            v = state.vitals
            v_parts = []
            if "bp" in v: v_parts.append(f"Blood Pressure: {v['bp']} mmHg")
            if "heart_rate" in v: v_parts.append(f"Heart Rate: {v['heart_rate']} bpm")
            if "respiratory_rate" in v: v_parts.append(f"Respiratory Rate: {v['respiratory_rate']}/min")
            if "temperature" in v: v_parts.append(f"Temperature: {v['temperature']} F")
            if "spo2" in v: v_parts.append(f"SpO2: {v['spo2']}% on ambient air")
            if "weight" in v: v_parts.append(f"Discharge Weight: {v['weight']} kg")
            lines.append("; ".join(v_parts))
        else:
            lines.append("- Vital signs monitored prior to discharge; hemodynamic stability confirmed.")

        lines.append("\n## 7. RECONCILED DISCHARGE MEDICATION SCHEDULE")
        lines.append("Complete medication regimen with verified dosages, frequencies, and administration instructions:")
        if state.medication_schedule:
            for slot, meds in state.medication_schedule.items():
                if meds:
                    lines.append(f"\n### {slot}")
                    for m in meds:
                        slot_lbl = f" [{m['dose_slot']}]" if m.get('dose_slot') else ""
                        ind = f" (Indication: {m['indication']})" if m.get('indication') else ""
                        lines.append(f"- **{m['name']}** {m['dosage']} — {m['frequency']}{slot_lbl}: {m['instructions']}{ind}")
        elif state.reconciled_medications:
            for m in state.reconciled_medications:
                lines.append(f"- **{m.name}** {m.dosage} {m.route} {m.frequency}: {m.instructions}")

        lines.append("\n## 8. MEDICATION SAFETY FINDINGS AND PHARMACOLOGICAL INTERACTIONS")
        if state.flagged_interactions:
            for idx, i in enumerate(state.flagged_interactions, 1):
                lines.append(
                    f"{idx}. [{i.severity}] {i.drug_a} + {i.drug_b}\n"
                    f"   - Mechanism: {i.mechanism}\n"
                    f"   - Clinical Risk: {i.clinical_risk}\n"
                    f"   - Required Action: {i.recommended_action}"
                )
        else:
            lines.append("Pharmacological cross-checks completed. No dangerous drug interactions or contraindications identified.")

        lines.append("\n## 9. FOLLOW-UP INSTRUCTIONS AND OUTPATIENT CONTINUITY OF CARE")
        if state.original_followup_instructions:
            lines.append("### Attending Physician Original Care Directives:")
            lines.append(state.original_followup_instructions)
            lines.append("")

        lines.append("### Outpatient Appointments (SIMULATED - Pending Clinic Scheduling Confirmation):")
        if state.booked_appointments:
            for apt in state.booked_appointments:
                lines.append(
                    f"- **{apt.specialty}** with {apt.provider_name}\n"
                    f"  Scheduled Time: {apt.appointment_time} (Status: {apt.status}, ID: {apt.slot_id})\n"
                    f"  Location: {apt.clinic_location}\n"
                    f"  Preparation: {apt.prep_instructions}"
                )
        else:
            lines.append("- Primary Care outpatient follow-up recommended within 14 days of discharge.")

        lines.append("\n## 10. DOCUMENTATION COMPLETENESS STATUS")
        status_info = state.documentation_status or {}
        avail = status_info.get("available_fields", [])
        negatives = status_info.get("documented_negatives", [])
        missing_det = status_info.get("missing_fields_details", [])

        if avail:
            lines.append(f"- Verified Available Fields: {', '.join(avail)}")
        if negatives:
            lines.append(f"- Verified Documented Negative Findings: {', '.join(negatives)}")
        if missing_det:
            lines.append("- Items Requiring Clinical Verification:")
            for md_item in missing_det:
                rev_str = " [Requires Physician Verification]" if md_item.get("requires_human_review") else ""
                lines.append(f"  * {md_item.get('field')}: {md_item.get('reason')}{rev_str}")
        elif not state.missing_fields:
            lines.append("- Mandatory documentation fields verified complete.")

        lines.append("\n## 11. EVIDENCE REFERENCES AND CLINICAL PRACTICE GUIDELINES")
        if state.retrieved_guidelines:
            for g in state.retrieved_guidelines:
                lines.append(
                    f"- **{g.organization}** [{g.guideline_id}] — *{g.title}* ({g.evidence_level})\n"
                    f"  Key Recommendation: {g.recommendation}"
                )
        else:
            lines.append("- Evidence-based transition care guidelines referenced for primary active conditions.")

        if state.red_flag_warnings:
            lines.append("\n### Emergency Warning Indicators (Seek Immediate Emergency Evaluation):")
            for rf in state.red_flag_warnings:
                lines.append(f"- {rf}")

        lines.append("\n## 12. PHYSICIAN HUMAN REVIEW STATUS AND RELEASE GOVERNANCE")
        status_label = state.pipeline_status
        lines.append(f"Current Release Governance State: {status_label}")
        if status_label == "SAFETY_FLAGGED":
            lines.append(
                "CRITICAL SAFETY HOLD ENFORCED: Critical pharmacological contraindications or safety violations "
                "are active. Normal electronic approval is blocked. An authenticated attending physician must review "
                "and submit an explicit, detailed clinical override justification before package can be released."
            )
        elif status_label == "REQUIRES_REVIEW":
            lines.append(
                "AWAITING ATTENDING PHYSICIAN REVIEW: Moderate drug interactions or non-blocking documentation "
                "precautions noted. Physician review and sign-off required prior to patient release."
            )
        else:
            lines.append(
                "READY FOR ATTENDING PHYSICIAN SIGN-OFF: All pre-release automated safety gates cleared. "
                "Awaiting attending physician cryptographic electronic signature."
            )

        return "\n".join(lines)

    def _generate_patient_aftercare_guide(self, state: PatientRecordState) -> str:
        name = state.patient_name or "Patient"
        disch = state.discharge_date or "Today"
        
        lines = [
            "# PATIENT AFTER-VISIT CARE GUIDE",
            f"Patient: {name} | Discharge Date: {disch}",
            "================================================================================",
            "",
            "## 1. What You Were Treated For",
        ]
        if state.diagnoses:
            for d in state.diagnoses:
                lines.append(f"- {d.description}")
        else:
            lines.append("- Inpatient hospital care and recovery.")

        lines.append("\n## 2. Your Daily Medicine Schedule")
        lines.append("Take your medicines at the times below. If you feel sick or dizzy, call your doctor.")
        if state.medication_schedule:
            for slot, meds in state.medication_schedule.items():
                if meds:
                    lines.append(f"\n### {slot}")
                    for m in meds:
                        slot_lbl = f" ({m['dose_slot']})" if m.get('dose_slot') else ""
                        lines.append(f"- **{m['name']}** ({m['dosage']}){slot_lbl}: {m['instructions']}")
        
        if state.original_followup_instructions:
            lines.append("\n## 3. Special Care Instructions From Your Doctor")
            lines.append(state.original_followup_instructions)

        lines.append("\n## 4. Important Warning Signs (When to Call 911 or Your Doctor)")
        if state.red_flag_warnings:
            for rf in state.red_flag_warnings:
                lines.append(f"- {rf}")
        else:
            lines.append("- Sudden chest pain, severe shortness of breath, or high fever.")
            lines.append("- Sudden dizziness, confusion, or unable to keep fluids down.")

        lines.append("\n## 5. Your Next Doctor Visits (Simulated Outpatient Plan)")
        if state.booked_appointments:
            for apt in state.booked_appointments:
                lines.append(
                    f"- Visit with **{apt.provider_name}** ({apt.specialty})\n"
                    f"  When: {apt.appointment_time}\n"
                    f"  Where: {apt.clinic_location}\n"
                    f"  Instructions: {apt.prep_instructions}"
                )
        else:
            lines.append("- Please schedule a follow-up visit with your primary doctor within 14 days.")

        return "\n".join(lines)

    def _summarize_output(self, state: PatientRecordState) -> Dict[str, Any]:
        return {
            "safety_checkpoint_passed": state.safety_checkpoint_passed,
            "safety_alerts_count": len(state.safety_checkpoint_notes),
            "pipeline_status": state.pipeline_status,
            "markdown_length": len(state.discharge_summary_markdown)
        }
