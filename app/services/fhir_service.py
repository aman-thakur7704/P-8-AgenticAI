"""
HL7 FHIR R4 Bundle Serialization Service
Transforms internal DischargePackage and PatientRecordState into standard HL7 FHIR R4 Document Bundles
compatible with EHR systems (Epic, Cerner, SMART on FHIR).
"""

from typing import Dict, Any, List
from datetime import datetime, timezone
import uuid

class FHIRService:
    @staticmethod
    def create_discharge_document_bundle(package_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Builds a compliant HL7 FHIR R4 Bundle of type 'document'.
        Includes Composition, Patient, Encounter, Condition (ICD-10), MedicationRequest, and Provenance.
        """
        bundle_id = f"urn:uuid:{uuid.uuid4()}"
        patient_id = f"urn:uuid:{uuid.uuid4()}"
        composition_id = f"urn:uuid:{uuid.uuid4()}"
        encounter_id = f"urn:uuid:{uuid.uuid4()}"
        now_iso = datetime.now(timezone.utc).isoformat()

        entries: List[Dict[str, Any]] = []

        # 1. Composition Resource (Discharge Summary Document Root)
        composition = {
            "resourceType": "Composition",
            "id": composition_id.replace("urn:uuid:", ""),
            "status": "final",
            "text": {
                "status": "generated",
                "div": f"<div xmlns=\"http://www.w3.org/1999/xhtml\"><p><b>Hospital Discharge Summary</b> for {package_data.get('patient_name') or 'Patient'} (MRN: {package_data.get('patient_mrn', 'Unknown')}). Release Status: {package_data.get('release_status', 'FINAL')}.</p></div>"
            },
            "type": {
                "coding": [
                    {
                        "system": "http://loinc.org",
                        "code": "18842-5",
                        "display": "Discharge summary"
                    }
                ],
                "text": "Hospital Discharge Summary"
            },
            "subject": {
                "reference": patient_id,
                "display": package_data.get("patient_name") or "Inpatient"
            },
            "encounter": {
                "reference": encounter_id
            },
            "date": now_iso,
            "title": "Hospital Discharge Summary & Reconciled Transition Care Plan",
            "author": [
                {
                    "display": (package_data.get("signoff") or {}).get("doctor_name") or "Attending Physician, MD"
                }
            ],
            "section": [
                {
                    "title": "Hospital Course and Discharge Narrative",
                    "code": {
                        "coding": [{"system": "http://loinc.org", "code": "8648-8", "display": "Hospital course Narrative"}]
                    },
                    "text": {
                        "status": "generated",
                        "div": f"<div xmlns='http://www.w3.org/1999/xhtml'><p>{package_data.get('summary_markdown', '')[:300]}...</p></div>"
                    }
                },
                {
                    "title": "Pharmacological Reconciliation & Safety Alerts",
                    "code": {
                        "coding": [{"system": "http://loinc.org", "code": "10160-0", "display": "History of Medication use Narrative"}]
                    },
                    "text": {
                        "status": "generated",
                        "div": f"<div xmlns='http://www.w3.org/1999/xhtml'><p>Safety Status: {package_data.get('safety_status')}</p></div>"
                    }
                }
            ]
        }
        entries.append({"fullUrl": composition_id, "resource": composition})

        # 2. Patient Resource
        patient = {
            "resourceType": "Patient",
            "id": patient_id.replace("urn:uuid:", ""),
            "identifier": [
                {
                    "use": "usual",
                    "system": "http://hospital.smarthealth.org/mrn",
                    "value": package_data.get("patient_mrn") or "MRN-UNKNOWN"
                }
            ],
            "name": [
                {
                    "use": "official",
                    "text": package_data.get("patient_name") or "Patient"
                }
            ]
        }
        entries.append({"fullUrl": patient_id, "resource": patient})

        # 3. Encounter Resource
        encounter = {
            "resourceType": "Encounter",
            "id": encounter_id.replace("urn:uuid:", ""),
            "status": "finished",
            "class": {
                "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                "code": "IMP",
                "display": "inpatient encounter"
            },
            "subject": {
                "reference": patient_id
            }
        }
        entries.append({"fullUrl": encounter_id, "resource": encounter})

        # 4. Condition Resources (Structured ICD-10 Diagnoses)
        for diag in package_data.get("diagnoses", []):
            cond_id = f"urn:uuid:{uuid.uuid4()}"
            code_val = diag.get("code") or "R69"
            desc_val = diag.get("description") or "Diagnosis"
            condition = {
                "resourceType": "Condition",
                "id": cond_id.replace("urn:uuid:", ""),
                "clinicalStatus": {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                            "code": "active"
                        }
                    ]
                },
                "category": [
                    {
                        "coding": [
                            {
                                "system": "http://terminology.hl7.org/CodeSystem/condition-category",
                                "code": "encounter-diagnosis",
                                "display": "Encounter Diagnosis"
                            }
                        ]
                    }
                ],
                "code": {
                    "coding": [
                        {
                            "system": "http://hl7.org/fhir/sid/icd-10-cm",
                            "code": code_val,
                            "display": desc_val
                        }
                    ],
                    "text": desc_val
                },
                "subject": {
                    "reference": patient_id
                }
            }
            entries.append({"fullUrl": cond_id, "resource": condition})

        # 5. MedicationRequest Resources
        schedule = package_data.get("medication_schedule") or {}
        for period, meds in schedule.items():
            for m in meds:
                med_id = f"urn:uuid:{uuid.uuid4()}"
                med_req = {
                    "resourceType": "MedicationRequest",
                    "id": med_id.replace("urn:uuid:", ""),
                    "status": "active",
                    "intent": "order",
                    "medicationCodeableConcept": {
                        "text": m.get("name", "Medication")
                    },
                    "subject": {
                        "reference": patient_id
                    },
                    "dosageInstruction": [
                        {
                            "text": f"{m.get('dosage', '')} - {m.get('instructions', '')}",
                            "timing": {
                                "code": {
                                    "text": period
                                }
                            }
                        }
                    ]
                }
                entries.append({"fullUrl": med_id, "resource": med_req})

        # 6. Provenance Resource (Doctor Sign-off & Cryptographic Seal)
        signoff = package_data.get("signoff")
        if signoff:
            prov_id = f"urn:uuid:{uuid.uuid4()}"
            provenance = {
                "resourceType": "Provenance",
                "id": prov_id.replace("urn:uuid:", ""),
                "target": [{"reference": composition_id}],
                "recorded": signoff.get("signed_at") or now_iso,
                "agent": [
                    {
                        "type": {
                            "coding": [
                                {
                                    "system": "http://terminology.hl7.org/CodeSystem/provenance-participant-type",
                                    "code": "author",
                                    "display": "Author"
                                }
                            ]
                        },
                        "who": {
                            "display": signoff.get("doctor_name", "Attending Physician")
                        }
                    }
                ],
                "signature": [
                    {
                        "type": [
                            {
                                "system": "urn:iso-astm:E1762-95:2013",
                                "code": "1.2.840.10065.1.12.1.1",
                                "display": "Author's Signature"
                            }
                        ],
                        "when": signoff.get("signed_at") or now_iso,
                        "who": {
                            "display": signoff.get("doctor_name")
                        },
                        "data": signoff.get("signature_hash", "UNSEALED")
                    }
                ]
            }
            entries.append({"fullUrl": prov_id, "resource": provenance})

        # Construct final Document Bundle
        return {
            "resourceType": "Bundle",
            "id": bundle_id.replace("urn:uuid:", ""),
            "meta": {
                "lastUpdated": now_iso,
                "profile": ["http://hl7.org/fhir/us/core/StructureDefinition/us-core-documentbundle"]
            },
            "type": "document",
            "timestamp": now_iso,
            "total": len(entries),
            "entry": entries
        }

fhir_service = FHIRService()
