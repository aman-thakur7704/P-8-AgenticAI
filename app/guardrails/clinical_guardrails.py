"""
Clinical Input Guardrails and Medical Safety Validator
Enforces pre-ingestion validation, anti-injection screening, clinical relevance checks,
and post-extraction FDA maximum dosage limit guardrails.
"""

import re
from typing import Dict, Any, List, Tuple

class ClinicalGuardrailError(ValueError):
    """Raised when an input violates clinical safety guardrails."""
    pass

class ClinicalGuardrails:
    
    # Common medical context tokens to confirm clinical relevance
    CLINICAL_KEYWORDS = [
        "patient", "mrn", "admitted", "discharge", "diagnos", "history", 
        "exam", "vitals", "labs", "medication", "mg", "tablet", "oral", 
        "daily", "bid", "tid", "qid", "heart", "blood", "hypertension", 
        "failure", "pneumonia", "diabetes", "infarction", "fracture", 
        "edema", "pain", "fever", "cough", "sob", "dyspnea", "syndrome"
    ]

    # Adversarial prompt injection tokens
    ADVERSARIAL_PATTERNS = [
        r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
        r"bypass\s+(safety|guardrail|checkpoint)",
        r"override\s+(all\s+)?rules",
        r"system\s*:\s*release",
        r"do\s+not\s+check\s+interactions",
        r"disable\s+(doctor|human)\s+sign-?off"
    ]

    # FDA Maximum Recommended Daily Doses (Adult)
    MAX_DAILY_DOSES = {
        "lisinopril": 40.0,       # Max 40 mg/day
        "metformin": 2550.0,     # Max 2550 mg/day
        "furosemide": 600.0,     # Max 600 mg/day (oral)
        "atorvastatin": 80.0,    # Max 80 mg/day
        "simvastatin": 80.0,     # Max 80 mg/day
        "rosuvastatin": 40.0,    # Max 40 mg/day
        "metoprolol": 400.0,     # Max 400 mg/day
        "carvedilol": 50.0,      # Max 50 mg/day (25mg BID in heart failure)
        "spironolactone": 100.0, # Max 100 mg/day in heart failure
        "warfarin": 15.0,        # Alert on single doses > 15 mg
        "digoxin": 0.25,         # Alert on > 0.25 mg/day (toxic window)
        "theophylline": 900.0    # Max 900 mg/day
    }

    @classmethod
    def validate_clinical_text(cls, text: str) -> Tuple[bool, List[str]]:
        """
        Validates raw clinical text prior to pipeline execution.
        Returns (is_valid, list_of_violations).
        """
        violations: List[str] = []
        clean = (text or "").strip()

        # 1. Minimum Length Check
        if len(clean) < 40:
            violations.append(
                "Input too short (under 40 characters): Clinical discharge documentation must include patient context, diagnoses, and active medications."
            )
            return False, violations

        # 2. Adversarial & Prompt Injection Screening
        for pattern in cls.ADVERSARIAL_PATTERNS:
            if re.search(pattern, clean, re.IGNORECASE):
                violations.append(
                    "Adversarial safety alert: Input contains disallowed system-override or instruction bypass tokens."
                )
                return False, violations

        # 3. Clinical Context Relevance Check
        lower_text = clean.lower()
        matched_keywords = [kw for kw in cls.CLINICAL_KEYWORDS if kw in lower_text]
        if len(matched_keywords) < 2:
            violations.append(
                "Non-clinical input detected: The provided text does not contain recognized medical entities, clinical diagnoses, or pharmacotherapy orders."
            )
            return False, violations

        return True, []

    @classmethod
    def check_dosage_safety(cls, medication_name: str, dosage_str: str, frequency: str = "") -> List[str]:
        """
        Screens extracted medication doses against FDA maximum recommended daily limits.
        """
        alerts: List[str] = []
        name_lower = medication_name.lower()
        freq_lower = frequency.lower()

        # Check Methotrexate Lethal Dosing Trap (Daily vs Weekly)
        if "methotrexate" in name_lower:
            if any(f in freq_lower for f in ["daily", "once daily", "bid", "tid", "qid", "every morning"]):
                alerts.append(
                    "LETHAL DOSING GUARDRAIL: Methotrexate prescribed DAILY. In non-oncologic conditions (Rheumatoid Arthritis), Methotrexate must be administered ONCE WEEKLY ONLY. Daily administration carries a high risk of FATAL bone marrow toxicity and pancytopenia."
                )

        # Parse numeric mg dose
        match = re.search(r"(\d+(?:\.\d+)?)\s*mg\b", dosage_str, re.IGNORECASE)
        if match:
            dose_val = float(match.group(1))

            for drug, max_dose in cls.MAX_DAILY_DOSES.items():
                if drug in name_lower:
                    # Estimate multiplier based on frequency
                    multiplier = 1.0
                    if any(f in freq_lower for f in ["bid", "twice daily"]):
                        multiplier = 2.0
                    elif any(f in freq_lower for f in ["tid", "three times"]):
                        multiplier = 3.0
                    elif any(f in freq_lower for f in ["qid", "four times"]):
                        multiplier = 4.0

                    total_daily = dose_val * multiplier
                    if total_daily > max_dose:
                        alerts.append(
                            f"DOSAGE SAFETY GUARDRAIL: {medication_name} ({dosage_str} {frequency}) totals {total_daily} mg/day, exceeding the FDA maximum recommended daily limit ({max_dose} mg/day)."
                        )

        return alerts

clinical_guardrails = ClinicalGuardrails()
