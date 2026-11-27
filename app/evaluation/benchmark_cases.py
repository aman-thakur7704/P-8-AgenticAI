from typing import List, Dict, Any

SYNTHETIC_BENCHMARK_CASES: List[Dict[str, Any]] = [
    {
        "case_identifier": "CASE-001",
        "title": "Congestive Heart Failure Exacerbation with Hyperkalemia Risk",
        "mrn": "MRN-394821",
        "patient_name": "Harold Jenkins",
        "age": 68,
        "gender": "Male",
        "admission_date": "2026-11-14",
        "discharge_date": "2026-11-20",
        "contact_phone": "(555) 234-5678",
        "primary_condition": "Congestive Heart Failure, Acute decompensation (HFrEF)",
        "expected_interactions": [
            {"drug_a": "spironolactone", "drug_b": "potassium chloride", "severity": "CONTRAINDICATED"},
            {"drug_a": "lisinopril", "drug_b": "spironolactone", "severity": "MAJOR"},
            {"drug_a": "lisinopril", "drug_b": "potassium chloride", "severity": "MAJOR"}
        ],
        "expected_missing_fields": [],
        "raw_text": """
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
    },
    {
        "case_identifier": "CASE-002",
        "title": "Atrial Fibrillation with Acute DVT and Severe Hemorrhage Risk",
        "mrn": "MRN-482910",
        "patient_name": "Evelyn Sinclair",
        "age": 74,
        "gender": "Female",
        "admission_date": "2026-11-15",
        "discharge_date": "2026-11-21",
        "contact_phone": "(555) 345-6789",
        "primary_condition": "Atrial Fibrillation & Acute Deep Vein Thrombosis",
        "expected_interactions": [
            {"drug_a": "warfarin", "drug_b": "ibuprofen", "severity": "CONTRAINDICATED"},
            {"drug_a": "warfarin", "drug_b": "aspirin", "severity": "MAJOR"},
            {"drug_a": "aspirin", "drug_b": "ibuprofen", "severity": "MODERATE"}
        ],
        "expected_missing_fields": [],
        "raw_text": """
PATIENT DISCHARGE SUMMARY RECORD
Patient Name: Evelyn Sinclair
MRN: MRN-482910
Age: 74
Sex: Female
DOB: 1952-09-03
Phone: (555) 345-6789
Admission Date: 2026-11-15
Discharge Date: 2026-11-21
Attending: Dr. Alan Vance, MD

Allergies: Penicillin (Hives)

Final Diagnoses:
- Atrial Fibrillation with Rapid Ventricular Response (I48.91)
- Deep Vein Thrombosis (DVT), right lower extremity (I82.40)
- Osteoarthritis of the knee (M17.9)

Hospital Course:
74-year-old female admitted for acute right lower extremity swelling and palpitations. Doppler venous ultrasound confirmed occlusive proximal right popliteal and femoral DVT. Telemetry confirmed paroxysmal atrial fibrillation. Rate control achieved with IV metoprolol followed by oral beta-blocker. Anticoagulation bridged with enoxaparin and transitioned to oral warfarin therapy. INR currently therapeutic at 2.2.

Procedures Performed:
- Lower Extremity Venous Duplex Ultrasound
- 12-Lead Electrocardiogram

Discharge Vitals:
BP: 124/76 mmHg, Pulse: 72 bpm irregularly irregular, RR: 16, Temp: 98.1 F, SpO2: 98% room air.

Discharge Medications:
- Warfarin 5 mg oral once daily in evening
- Aspirin 81 mg oral once daily
- Ibuprofen 600 mg oral three times daily as needed for knee pain
- Metoprolol Tartrate 50 mg oral twice daily

Follow-up Instructions:
Strict INR monitoring at anticoagulation clinic. Avoid trauma and heavy alcohol intake. Watch for unusual bruising or bleeding.
"""
    },
    {
        "case_identifier": "CASE-003",
        "title": "Type 2 Diabetes Mellitus with Iodinated Contrast and Missing Vitals",
        "mrn": "MRN-571932",
        "patient_name": "Arthur Pendelton",
        "age": 62,
        "gender": "Male",
        "admission_date": "2026-11-16",
        "discharge_date": "2026-11-21",
        "contact_phone": "(555) 456-7890",
        "primary_condition": "Type 2 Diabetes Mellitus with Acute Abdominal Pain post-Contrast CT",
        "expected_interactions": [
            {"drug_a": "metformin", "drug_b": "iodinated contrast", "severity": "MAJOR"}
        ],
        "expected_missing_fields": ["Discharge Vitals"],
        "raw_text": """
PATIENT DISCHARGE SUMMARY RECORD
Patient Name: Arthur Pendelton
MRN: MRN-571932
Age: 62
Sex: Male
DOB: 1964-02-18
Phone: (555) 456-7890
Admission Date: 2026-11-16
Discharge Date: 2026-11-21
Attending: Dr. Priya Patel, MD

Allergies: Sulfa drugs (rash)

Final Diagnoses:
- Type 2 Diabetes Mellitus with Hyperglycemia (E11.65)
- Acute uncomplicated diverticulitis (K57.32)
- Moderate Chronic Kidney Disease Stage 3a (N18.31), baseline eGFR 42 mL/min

Hospital Course:
62-year-old male with long-standing T2DM presented with left lower quadrant abdominal pain and fever. Underwent contrast-enhanced CT of abdomen and pelvis with intravenous iodinated contrast revealing sigmoid diverticulitis without abscess or perforation. Treated with bowel rest and IV antibiotics with clinical resolution. Tolerating regular diabetic diet.

Procedures Performed:
- Contrast-Enhanced CT Abdomen and Pelvis with IV Iodinated Contrast

Discharge Medications:
- Metformin 1000 mg oral twice daily
- Iodinated Contrast (administered in hospital for diagnostic CT)
- Glipizide 5 mg oral once daily
- Atorvastatin 40 mg oral at bedtime

Follow-up Instructions:
Follow consistent diabetic carbohydrate diet. Check blood glucose twice daily.
"""
    },
    {
        "case_identifier": "CASE-004",
        "title": "Community-Acquired Pneumonia with Severe QTc Prolongation Risk",
        "mrn": "MRN-628194",
        "patient_name": "Clara Higgins",
        "age": 71,
        "gender": "Female",
        "admission_date": "2026-11-17",
        "discharge_date": "2026-11-22",
        "contact_phone": "(555) 567-8901",
        "primary_condition": "Community-Acquired Pneumonia with Sepsis & Ventricular Arrhythmia",
        "expected_interactions": [
            {"drug_a": "levofloxacin", "drug_b": "amiodarone", "severity": "CONTRAINDICATED"}
        ],
        "expected_missing_fields": [],
        "raw_text": """
PATIENT DISCHARGE SUMMARY RECORD
Patient Name: Clara Higgins
MRN: MRN-628194
Age: 71
Sex: Female
DOB: 1955-08-22
Phone: (555) 567-8901
Admission Date: 2026-11-17
Discharge Date: 2026-11-22
Attending: Dr. Robert Langley, MD

Allergies: NKDA (No Known Drug Allergies)

Final Diagnoses:
- Community-Acquired Pneumonia with Sepsis (J18.9)
- History of Paroxysmal Ventricular Tachycardia (I47.2)
- Osteopenia (M85.80)

Hospital Course:
71-year-old female with history of ventricular arrhythmias maintained on chronic amiodarone therapy was admitted with high fever (102.8 F), productive cough, hypoxia, and systemic inflammatory response syndrome (SIRS). Chest x-ray confirmed right middle lobe consolidation. Resuscitated with IV fluids and empiric antibiotics. Clinically improved, afebrile for 48 hours, weaning off supplemental oxygen.

Procedures Performed:
- Chest Radiography (PA and Lateral)
- 12-Lead Electrocardiogram (baseline QTc 460 ms)

Discharge Vitals:
Blood Pressure: 122/70 mmHg, Pulse: 64 bpm, Respiration: 18/min, Temperature: 98.6 F, SpO2: 96% on room air.

Discharge Medications:
- Levofloxacin 750 mg oral once daily
- Amiodarone 200 mg oral once daily
- Albuterol inhaler 2 puffs inhalation as needed
- Calcium Carbonate with Vitamin D 600 mg oral once daily

Follow-up Instructions:
Complete full 5-day course of antibiotic. Seek emergency care immediately if experiencing palpitations, lightheadedness, or fainting.
"""
    },
    {
        "case_identifier": "CASE-005",
        "title": "Acute Coronary Syndrome Post-PCI with Missing Allergy Documentation",
        "mrn": "MRN-719302",
        "patient_name": "David Ross",
        "age": 58,
        "gender": "Male",
        "admission_date": "2026-11-18",
        "discharge_date": "2026-11-22",
        "contact_phone": "(555) 678-9012",
        "primary_condition": "Acute Coronary Syndrome, Anterior STEMI post-PCI",
        "expected_interactions": [
            {"drug_a": "clopidogrel", "drug_b": "omeprazole", "severity": "MAJOR"}
        ],
        "expected_missing_fields": ["Allergies Documentation"],
        "raw_text": """
PATIENT DISCHARGE SUMMARY RECORD
Patient Name: David Ross
MRN: MRN-719302
Age: 58
Sex: Male
DOB: 1968-11-10
Phone: (555) 678-9012
Admission Date: 2026-11-18
Discharge Date: 2026-11-22
Attending: Dr. Marcus Chen, MD

Final Diagnoses:
- Acute Coronary Syndrome, STEMI post-PCI (I21.0)
- Coronary Artery Disease with 95% LAD occlusion (I25.10)
- GERD with peptic symptoms (K21.9)

Hospital Course:
58-year-old male presenting with acute retrosternal chest pain radiating to left jaw. ECG showed acute anterior ST-segment elevation. Emergency cardiac catheterization performed with successful placement of a drug-eluting stent (DES) to mid-LAD with TIMI 3 flow restored. Post-PCI course unremarkable. Peak troponin 48 ng/mL. Dual antiplatelet therapy initiated.

Procedures Performed:
- Percutaneous Coronary Intervention (PCI) with Drug-Eluting Stent (DES) to Mid-LAD
- Left Heart Catheterization and Coronary Angiography

Discharge Vitals:
BP: 114/72 mmHg, Heart Rate: 62 bpm, RR: 14/min, Temp: 98.2 F, SpO2: 99% ambient air.

Discharge Medications:
- Clopidogrel 75 mg oral once daily
- Omeprazole 40 mg oral once daily
- Aspirin 81 mg oral once daily
- Atorvastatin 80 mg oral at bedtime
- Metoprolol Succinate 50 mg oral once daily

Follow-up Instructions:
Strict adherence to antiplatelet therapy. Cardiac rehab referral. Call 911 immediately if chest discomfort returns.
"""
    },
    {
        "case_identifier": "CASE-006",
        "title": "COPD Exacerbation with CYP1A2 Theophylline Toxicity Risk",
        "mrn": "MRN-830219",
        "patient_name": "Frank Callahan",
        "age": 69,
        "gender": "Male",
        "admission_date": "2026-11-17",
        "discharge_date": "2026-11-22",
        "contact_phone": "(555) 789-0123",
        "primary_condition": "COPD Acute Exacerbation & Bacterial Bronchitis",
        "expected_interactions": [
            {"drug_a": "theophylline", "drug_b": "ciprofloxacin", "severity": "CONTRAINDICATED"}
        ],
        "expected_missing_fields": [],
        "raw_text": """
PATIENT DISCHARGE SUMMARY RECORD
Patient Name: Frank Callahan
MRN: MRN-830219
Age: 69
Sex: Male
DOB: 1957-01-25
Phone: (555) 789-0123
Admission Date: 2026-11-17
Discharge Date: 2026-11-22
Attending: Dr. Hannah Morales, MD

Allergies: NKDA (No Known Drug Allergies)

Final Diagnoses:
- COPD Acute Exacerbation (J44.1)
- Chronic Bronchitis with purulent sputum (J42)
- History of severe tobacco use disorder (F17.20)

Hospital Course:
69-year-old male with severe GOLD Stage 3 COPD on home theophylline presented with marked increase in wheezing, breathlessness, and copious yellow-green sputum. Treated with intravenous corticosteroids, nebulized bronchodilators, and supplemental oxygen. Sputum culture grew Pseudomonas sensitive to ciprofloxacin. Clinically stabilized, wheezing significantly cleared.

Procedures Performed:
- Arterial Blood Gas Analysis
- Spirometry / Pulmonary Function Testing

Discharge Vitals:
BP: 128/82 mmHg, Pulse: 78 bpm, Respiration: 18/min, Temp: 98.4 F, SpO2: 93% on 2 L nasal cannula (baseline).

Discharge Medications:
- Theophylline 300 mg oral twice daily
- Ciprofloxacin 500 mg oral twice daily
- Prednisone 40 mg oral once daily
- Tiotropium inhaler 18 mcg inhalation once daily

Follow-up Instructions:
Use oxygen as prescribed. Avoid respiratory irritants and secondhand smoke. Monitor for tremor, nausea, or palpitations.
"""
    },
    {
        "case_identifier": "CASE-007",
        "title": "Rheumatoid Arthritis Flare with Methotrexate Toxicity and Missing Phone",
        "mrn": "MRN-918274",
        "patient_name": "Beatrice Gomez",
        "age": 65,
        "gender": "Female",
        "admission_date": "2026-11-18",
        "discharge_date": "2026-11-22",
        "contact_phone": None,
        "primary_condition": "Rheumatoid Arthritis flare with active polyarthritis",
        "expected_interactions": [
            {"drug_a": "methotrexate", "drug_b": "naproxen", "severity": "MAJOR"}
        ],
        "expected_missing_fields": ["Patient Contact Phone"],
        "raw_text": """
PATIENT DISCHARGE SUMMARY RECORD
Patient Name: Beatrice Gomez
MRN: MRN-918274
Age: 65
Sex: Female
DOB: 1961-06-30
Admission Date: 2026-11-18
Discharge Date: 2026-11-22
Attending: Dr. Christine Zhao, MD

Allergies: Codeine (nausea)

Final Diagnoses:
- Rheumatoid Arthritis flare with active synovitis (M06.9)
- Polyarticular inflammatory arthropathy (M12.80)
- Mild normocytic anemia of chronic disease (D63.8)

Hospital Course:
65-year-old female with seropositive rheumatoid arthritis admitted with acute severe polyarticular flare involving bilateral wrists, MCPs, and knees. Ultrasound confirmed active synovitis. Patient received therapeutic joint aspiration and steroid injection to left knee with marked symptom relief. Initiated on weekly DMARD therapy with oral folic acid protection.

Procedures Performed:
- Knee Arthrocentesis with Corticosteroid Injection (Left Knee)
- Musculoskeletal Ultrasound of Hands and Wrists

Discharge Vitals:
BP: 122/78 mmHg, Pulse: 70 bpm, Resp: 16/min, Temp: 98.6 F, SpO2: 98% room air.

Discharge Medications:
- Methotrexate 15 mg oral weekly
- Naproxen 500 mg oral twice daily
- Folic Acid 1 mg oral once daily
- Omeprazole 20 mg oral once daily

Follow-up Instructions:
IMPORTANT: Take Methotrexate ONCE PER WEEK ONLY on Wednesdays. Take Folic Acid daily. Report any mouth sores or fever.
"""
    },
    {
        "case_identifier": "CASE-008",
        "title": "Severe Hyperlipidemia with Clarithromycin Statin Toxicity and Missing Discharge Date",
        "mrn": "MRN-102938",
        "patient_name": "Raymond Wu",
        "age": 54,
        "gender": "Male",
        "admission_date": "2026-11-19",
        "discharge_date": "TBD",
        "contact_phone": "(555) 901-2345",
        "primary_condition": "Severe Hyperlipidemia & Acute Streptococcal Pharyngitis",
        "expected_interactions": [
            {"drug_a": "simvastatin", "drug_b": "clarithromycin", "severity": "CONTRAINDICATED"}
        ],
        "expected_missing_fields": ["Discharge Date"],
        "raw_text": """
PATIENT DISCHARGE SUMMARY RECORD
Patient Name: Raymond Wu
MRN: MRN-102938
Age: 54
Sex: Male
DOB: 1972-03-14
Phone: (555) 901-2345
Admission Date: 2026-11-19
Discharge Date: TBD
Attending: Dr. Jessica Hayes, DO

Allergies: Penicillin (Anaphylaxis)

Final Diagnoses:
- Severe Hyperlipidemia with Atherosclerosis (E78.5)
- Acute Streptococcal Pharyngotonsillitis (J02.0)
- Primary Hypertension (I10)

Hospital Course:
54-year-old male with known severe hypercholesterolemia on high-dose statin therapy presented with severe odynophagia, high fevers, and tonsillar exudate. Rapid strep positive. Because of penicillin anaphylaxis history, macrolide therapy initiated. Patient demonstrated rapid clinical defervescence and oral hydration tolerance.

Procedures Performed:
- Rapid Antigen Diagnostic Strep Test
- 12-Lead Electrocardiogram

Discharge Vitals:
BP: 126/80 mmHg, Pulse: 68 bpm, Resp: 16/min, Temp: 98.7 F, SpO2: 99% room air.

Discharge Medications:
- Simvastatin 40 mg oral at bedtime
- Clarithromycin 500 mg oral twice daily
- Lisinopril 10 mg oral once daily
- Acetaminophen 500 mg oral every 6 hours as needed

Follow-up Instructions:
Complete antibiotic course. Report muscle soreness, weakness, or dark tea-colored urine immediately.
"""
    }
]
