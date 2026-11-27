import re
from typing import Dict, Any, List
from app.agents.base_agent import BaseAgent
from app.pipeline.state import PatientRecordState
from app.models.schemas import DiagnosisItem, ProcedureItem, MedicationItem

class RecordReaderAgent(BaseAgent):
    """
    Agent 1: Record Reader Agent
    Parses unstructured and semi-structured clinical case records into typed,
    normalized medical entities: diagnoses, inpatient procedures, discharge medications,
    labs, vitals, and flags missing mandatory fields.
    """

    def __init__(self):
        super().__init__(
            name="Record Reader Agent",
            role_description="Extracts and structures clinical diagnoses, procedures, medications, and identifies missing fields.",
            step_number=1
        )

    def process(self, state: PatientRecordState) -> PatientRecordState:
        text = state.raw_case_text

        # 1. Demographics Extraction
        mrn_match = re.search(r"MRN\s*[:#]?\s*([A-Z0-9\-]+)", text, re.IGNORECASE)
        if mrn_match and not state.patient_mrn:
            state.patient_mrn = mrn_match.group(1).strip()

        name_match = re.search(r"Patient(?:\s+Name)?\s*[:\-]\s*([A-Za-z\s,\.]+?)(?:\n|Age|DOB|MRN|Sex)", text, re.IGNORECASE)
        if name_match and not state.patient_name:
            state.patient_name = name_match.group(1).strip().replace("\n", "")

        age_match = re.search(r"Age\s*[:\-]?\s*(\d{1,3})", text, re.IGNORECASE)
        if age_match:
            state.age = int(age_match.group(1))

        gender_match = re.search(r"(?:Gender|Sex)\s*[:\-]?\s*(Male|Female|Non-binary|M|F)", text, re.IGNORECASE)
        if gender_match:
            g = gender_match.group(1).upper()
            state.gender = "Male" if g in ["M", "MALE"] else ("Female" if g in ["F", "FEMALE"] else g)

        adm_match = re.search(r"(?:Admission Date|Admitted)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\w+ \d{1,2}, \d{4})", text, re.IGNORECASE)
        if adm_match:
            state.admission_date = adm_match.group(1).strip()

        disch_match = re.search(r"(?:Discharge Date|Discharged)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\w+ \d{1,2}, \d{4})", text, re.IGNORECASE)
        if disch_match:
            state.discharge_date = disch_match.group(1).strip()

        attending_match = re.search(r"Attending(?:\s+Physician)?\s*[:\-]?\s*([A-Za-z\s,\.]+?)(?:\n|Allergies|Final|Diagnos|MRN)", text, re.IGNORECASE)
        if attending_match and not state.attending_physician:
            state.attending_physician = attending_match.group(1).strip().replace("\n", "")

        # Hospital Course Extraction
        course_match = re.search(
            r"(?:Hospital Course|Brief Hospital Course)[\s:\-]+(.*?)(?=\n\s*(?:Procedures|Discharge Medications|Medications|Allergies|Discharge Vitals|Vitals|Labs|Follow-up|Discharge Instructions)|\n\n\n|\Z)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        if course_match:
            state.hospital_course = course_match.group(1).strip()

        # Clinician Original Follow-up Instructions Extraction
        followup_match = re.search(
            r"(?:Follow-up Instructions|Follow-up|Discharge Instructions|Instructions on Discharge)[\s:\-]+(.*?)(?=\n\s*(?:Procedures|Discharge Medications|Medications|Allergies|Discharge Vitals|Vitals|Labs)|\n\n\n|\Z)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        if followup_match:
            state.original_followup_instructions = followup_match.group(1).strip()

        # 2. Diagnoses Extraction
        diagnoses: List[DiagnosisItem] = []
        non_diag_headers = ["procedures", "surgical", "discharge medications", "medications", "allergies", "vitals", "phone", "contact", "labs", "serum", "egfr", "creatinine", "hospital course"]
        diag_section = re.search(
            r"(?:Final Diagnos(?:is|es)|Primary Diagnos(?:is|es)|Assessment & Plan)[\s:\-]+(.*?)(?=\n\s*(?:Procedures|Surgical|Hospital Course|Discharge Medications|Medications|Allergies|Vitals|Labs|Discharge Date|Phone|Contact)|\n\n|\Z)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        if diag_section:
            diag_text = diag_section.group(1)
            raw_lines = [re.sub(r"^[\s\-\*\d\.\)]+", "", line).strip() for line in diag_text.strip().split("\n") if line.strip()]
            for idx, line in enumerate(raw_lines):
                if any(line.lower().startswith(h) for h in non_diag_headers) or (":" in line and not line.lower().startswith("diagnosis")):
                    break
                if len(line) > 3 and not line.lower().startswith("plan"):
                    code_match = re.search(r"\(([A-Z]\d{2}(?:\.\d{1,2})?)\)", line)
                    code = code_match.group(1) if code_match else None
                    desc = re.sub(r"\([A-Z]\d{2}(?:\.\d{1,2})?\)", "", line).strip()
                    diagnoses.append(DiagnosisItem(
                        code=code,
                        description=desc,
                        type="Primary" if len(diagnoses) == 0 else "Secondary"
                    ))
        
        # Fallback if no specific section heading
        if not diagnoses:
            condition_keywords = [
                ("Congestive Heart Failure, Acute decompensation", "I50.9"),
                ("Atrial Fibrillation with Rapid Ventricular Response", "I48.91"),
                ("Deep Vein Thrombosis (DVT)", "I82.40"),
                ("Type 2 Diabetes Mellitus with Hyperglycemia", "E11.65"),
                ("Community-Acquired Pneumonia with Sepsis", "J18.9"),
                ("Acute Coronary Syndrome, STEMI post-PCI", "I21.0"),
                ("COPD Acute Exacerbation", "J44.1"),
                ("Rheumatoid Arthritis flare with active synovitis", "M06.9"),
                ("Severe Hyperlipidemia with Atherosclerosis", "E78.5")
            ]
            for kw, icd in condition_keywords:
                if re.search(r"\b" + re.escape(kw.split()[0]) + r"\b", text, re.IGNORECASE):
                    diagnoses.append(DiagnosisItem(code=icd, description=kw, type="Primary" if not diagnoses else "Secondary"))

        state.diagnoses = diagnoses

        # 3. Procedures Extraction
        procedures: List[ProcedureItem] = []
        non_proc_headers = ["discharge medications", "medications", "allergies", "vitals", "phone", "contact", "labs", "serum", "egfr", "creatinine", "hospital course", "follow-up"]
        proc_section = re.search(
            r"(?:Procedures(?: Performed)?|Surgical / Interventional Procedures)[\s:\-]+(.*?)(?=\n\s*(?:Discharge Medications|Medications|Allergies|Vitals|Labs|Discharge Date|Hospital Course|Phone|Contact)|\n\n|\Z)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        if proc_section:
            proc_text = proc_section.group(1)
            for line in proc_text.strip().split("\n"):
                clean_proc = re.sub(r"^[\s\-\*\d\.\)]+", "", line).strip()
                if any(clean_proc.lower().startswith(h) for h in non_proc_headers) or (":" in clean_proc and not clean_proc.lower().startswith("procedure")):
                    break
                if len(clean_proc) > 3:
                    procedures.append(ProcedureItem(name=clean_proc))
        
        if not procedures:
            for p_kw in ["Percutaneous Coronary Intervention (PCI)", "Cardiac Catheterization", "Thoracentesis", "CT Angiography", "Echocardiogram", "Endoscopy", "Knee Arthrocentesis"]:
                if p_kw.lower() in text.lower():
                    procedures.append(ProcedureItem(name=p_kw))

        state.procedures = procedures

        # 4. Discharge Medications Extraction
        meds: List[MedicationItem] = []
        non_med_prefixes = ["allergies", "vitals", "phone", "contact", "serum", "egfr", "creatinine", "inr", "labs", "follow-up", "follow up", "discharge instructions", "care plan", "pending", "diagnos", "procedure"]
        med_section = re.search(
            r"(?:Discharge Medications|Medications on Discharge|Active Medications)[\s:\-]+(.*?)(?=\n\s*(?:Allergies|Vitals|Phone|Contact|Labs|Serum|eGFR|Creatinine|Follow-up|Discharge Instructions|Care Plan|Pending)|\n\n|\Z)",
            text,
            re.DOTALL | re.IGNORECASE
        )
        med_raw_lines = []
        if med_section:
            for line in med_section.group(1).split("\n"):
                clean = re.sub(r"^[\s\-\*\d\.\)]+", "", line).strip()
                if not clean:
                    continue
                if any(clean.lower().startswith(p) for p in non_med_prefixes) or (":" in clean and not any(r in clean.lower() for r in ["oral", "daily", "mg", "tablet", "po"])):
                    break
                med_raw_lines.append(clean)
        
        # Regex for medication line parsing: e.g. "Lisinopril 20 mg oral daily", "Potassium Chloride 20 mEq oral once daily"
        med_pattern = re.compile(
            r"([A-Za-z\s\-/]+?)\s+(\d+(?:\.\d+)?\s*(?:mg|mcg|meq|mEq|g|mL|units?|tablets?|puffs?))\s+(oral|po|iv|subq|inhalation|topical)?\s*(once daily|daily|bid|twice daily|tid|three times daily|qid|weekly|every morning|at bedtime|as needed|prn)?",
            re.IGNORECASE
        )

        for line in med_raw_lines:
            match = med_pattern.search(line)
            if match:
                name = match.group(1).strip()
                dosage = match.group(2).strip()
                route = match.group(3).strip().capitalize() if match.group(3) else "Oral"
                freq = match.group(4).strip() if match.group(4) else "Daily"
                meds.append(MedicationItem(
                    name=name,
                    dosage=dosage,
                    route=route,
                    frequency=freq
                ))
            elif len(line) > 3 and not line.lower().startswith("none") and ":" not in line:
                if not any(line.lower().startswith(p) for p in non_med_prefixes):
                    meds.append(MedicationItem(
                        name=line.strip(),
                        dosage="As directed",
                        route="Oral",
                        frequency="Daily"
                    ))

        state.extracted_medications = meds

        # 5. Allergies Extraction (Accurate Documentation Classification)
        allergies = []
        allergy_status = "GENUINELY_ABSENT"
        allergy_match = re.search(r"Allergies\s*[:\-]\s*([^\n\r]+)", text, re.IGNORECASE)
        if allergy_match:
            raw_all = allergy_match.group(1).strip()
            raw_lower = raw_all.lower()
            if any(k in raw_lower for k in ["no known", "nka", "nkda", "denies", "none reported", "no drug allergies"]):
                allergies = ["NKDA (No Known Drug Allergies)"]
                allergy_status = "DOCUMENTED_NEGATIVE"
            elif any(k in raw_lower for k in ["unknown", "unobtainable", "unable to obtain", "deferred"]):
                allergies = ["Unknown (Requires Verification)"]
                allergy_status = "EXPLICITLY_UNKNOWN"
            else:
                allergies = [a.strip() for a in re.split(r"[,;]", raw_all) if a.strip()]
                allergy_status = "DOCUMENTED_POSITIVE"
        state.allergies = allergies

        # 6. Structured Discharge Vitals Extraction
        vitals = {}
        bp_match = re.search(r"\bBP\s*[:\-]?\s*(\d{2,3}/\d{2,3})\s*(?:mmHg)?", text, re.IGNORECASE)
        if bp_match:
            vitals["bp"] = bp_match.group(1)

        hr_match = re.search(r"(?:Heart Rate|Pulse|HR)\s*[:\-]?\s*(\d{2,3})\s*(?:bpm)?", text, re.IGNORECASE)
        if hr_match:
            vitals["heart_rate"] = int(hr_match.group(1))

        rr_match = re.search(r"(?:Resp Rate|RR|Respiratory Rate)\s*[:\-]?\s*(\d{1,2})\s*(?:/min|bpm)?", text, re.IGNORECASE)
        if rr_match:
            vitals["respiratory_rate"] = int(rr_match.group(1))

        temp_match = re.search(r"(?:Temp|Temperature)\s*[:\-]?\s*(\d{2,3}(?:\.\d)?)\s*(?:F|C)?", text, re.IGNORECASE)
        if temp_match:
            vitals["temperature"] = float(temp_match.group(1))

        spo2_match = re.search(r"(?:SpO2|O2 Sat(?:uration)?)\s*[:\-]?\s*(\d{2,3})\s*%", text, re.IGNORECASE)
        if spo2_match:
            vitals["spo2"] = int(spo2_match.group(1))

        wt_match = re.search(r"Weight\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(?:kg|lbs?)?", text, re.IGNORECASE)
        if wt_match:
            vitals["weight"] = float(wt_match.group(1))

        state.vitals = vitals

        # 7. Key Laboratory Values Extraction
        labs = {}
        pot_match = re.search(r"(?:Serum Potassium|Potassium|K\+?)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(?:mEq/L|mmol/L)?", text, re.IGNORECASE)
        if pot_match:
            labs["potassium"] = float(pot_match.group(1))

        egfr_match = re.search(r"(?:eGFR|GFR)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(?:mL/min)?", text, re.IGNORECASE)
        if egfr_match:
            labs["egfr"] = float(egfr_match.group(1))

        cr_match = re.search(r"(?:Creatinine|Cr)\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(?:mg/dL)?", text, re.IGNORECASE)
        if cr_match:
            labs["creatinine"] = float(cr_match.group(1))

        inr_match = re.search(r"(?:INR)\s*[:\-]?\s*(\d+(?:\.\d+)?)", text, re.IGNORECASE)
        if inr_match:
            labs["inr"] = float(inr_match.group(1))

        state.key_labs = labs

        # 8. Detailed Missing Fields & Documentation Status Analysis
        missing_fields = []
        missing_details = []
        available_fields = []
        documented_negatives = []
        unknown_fields = []

        if state.patient_name:
            available_fields.append("Patient Name")
        if state.patient_mrn:
            available_fields.append("MRN")
        if state.discharge_date and state.discharge_date.lower() not in ["tbd", "pending", "none", ""]:
            available_fields.append("Discharge Date")
        else:
            missing_fields.append("Discharge Date")
            missing_details.append({
                "field": "Discharge Date",
                "reason": "Discharge date is missing or marked pending",
                "source_context": "Discharge date required for continuity of care and legal documentation",
                "requires_human_review": True
            })

        if allergy_status in ["DOCUMENTED_POSITIVE", "DOCUMENTED_NEGATIVE"]:
            if allergy_status == "DOCUMENTED_NEGATIVE":
                documented_negatives.append("Allergies: NKDA (No Known Drug Allergies)")
            else:
                available_fields.append(f"Allergies: {', '.join(state.allergies)}")
        elif allergy_status == "EXPLICITLY_UNKNOWN":
            unknown_fields.append("Allergies: Explicitly Unknown")
            missing_fields.append("Allergies (Requires Verification)")
            missing_details.append({
                "field": "Allergies Documentation",
                "reason": "Allergy status documented as unknown/unobtainable",
                "source_context": "Clinical interview required to confirm allergy status prior to medication administration",
                "requires_human_review": True
            })
        else:
            missing_fields.append("Allergies Documentation")
            missing_details.append({
                "field": "Allergies Documentation",
                "reason": "No allergy documentation found in clinical record",
                "source_context": "Mandatory safety documentation missing from clinical record",
                "requires_human_review": True
            })

        vitals_present = bool(state.vitals) or bool(re.search(r"(?:BP|Blood Pressure|Pulse|Heart Rate|SpO2|Vitals)\s*[:\-]?\s*[\d/]+", text, re.IGNORECASE))
        if vitals_present:
            available_fields.append("Discharge Vitals")
        else:
            missing_fields.append("Discharge Vitals")
            missing_details.append({
                "field": "Discharge Vitals",
                "reason": "No discharge vital signs documented",
                "source_context": "Hemodynamic stability must be confirmed prior to discharge",
                "requires_human_review": True
            })

        phone_match = re.search(r"(?:Phone|Contact|Tel)\s*[:\-]?\s*[\d\-\(\)\s]{7,}", text, re.IGNORECASE)
        if phone_match:
            available_fields.append("Patient Contact Phone")
        else:
            missing_fields.append("Patient Contact Phone")
            missing_details.append({
                "field": "Patient Contact Phone",
                "reason": "Patient telephone or contact number not found",
                "source_context": "Post-discharge outreach and care transition coordination requires telephone contact",
                "requires_human_review": False
            })

        # Check medication completeness and FDA dosage guardrails
        from app.guardrails.clinical_guardrails import clinical_guardrails
        for m in meds:
            if m.dosage == "As directed" or not m.frequency:
                missing_fields.append(f"Incomplete dosing/frequency for {m.name}")
                missing_details.append({
                    "field": f"Medication Prescription: {m.name}",
                    "reason": f"Incomplete dosage or frequency ('{m.dosage}', '{m.frequency}')",
                    "source_context": f"Prescription line for {m.name} lacks definitive administration timing",
                    "requires_human_review": True
                })
            
            # FDA maximum safe dose guardrail check
            dosage_alerts = clinical_guardrails.check_dosage_safety(m.name, m.dosage, m.frequency)
            for alert in dosage_alerts:
                missing_fields.append(alert)
                missing_details.append({
                    "field": f"Medication Safety Guardrail: {m.name}",
                    "reason": alert,
                    "source_context": f"Exceeds recommended FDA dosing parameter for {m.name}",
                    "requires_human_review": True
                })

        state.missing_fields = missing_fields
        state.documentation_status = {
            "available_fields": available_fields,
            "documented_negatives": documented_negatives,
            "unknown_fields": unknown_fields,
            "missing_fields_details": missing_details
        }
        return state

    def _summarize_output(self, state: PatientRecordState) -> Dict[str, Any]:
        return {
            "diagnoses_count": len(state.diagnoses),
            "procedures_count": len(state.procedures),
            "medications_count": len(state.extracted_medications),
            "missing_fields_count": len(state.missing_fields),
            "missing_fields": state.missing_fields,
            "documentation_status": state.documentation_status
        }
