import logging
import math
import re
from collections import Counter
from typing import List, Dict, Any, Tuple, Optional
from app.models.schemas import GuidelineCitation

logger = logging.getLogger("clinical_discharge.tools.guideline_rag")

class GuidelineRAGTool:
    """
    High-performance semantic TF-IDF RAG engine over Clinical Practice Guidelines.
    Zero-dependency pure Python implementation for ultra-fast startup and memory efficiency.
    Supports grounded semantic retrieval, relevance scoring, and citation generation.
    """

    def __init__(self):
        self.guidelines: List[Dict[str, Any]] = [
            {
                "guideline_id": "GL-HF-2023",
                "condition": "Congestive Heart Failure / HFrEF / HFpEF",
                "organization": "AHA / ACC / HFSA",
                "title": "Guideline for the Management of Heart Failure: Post-Discharge Transitions of Care",
                "evidence_level": "Class I, Level of Evidence A",
                "content": (
                    "Post-discharge heart failure care requires structured multidisciplinary transition. "
                    "Patients must be prescribed guideline-directed medical therapy (GDMT: ARNI/ACEi, evidence-based beta-blocker, "
                    "MRA, and SGLT2 inhibitor) unless contraindicated. Daily weight monitoring must be performed every morning after "
                    "first voiding and before breakfast. An increase of >2-3 lbs in 24 hours or >5 lbs in 1 week indicates fluid retention. "
                    "Sodium intake restricted to <2,000 mg/day; fluid restriction to 1.5-2.0 L/day for severe hyponatremia. "
                    "Early outpatient follow-up within 7 to 10 days of hospital discharge reduces 30-day readmissions. "
                    "Renal function and serum electrolytes (potassium, creatinine) must be checked within 3 to 7 days post-discharge."
                ),
                "followup_specialty": "Cardiology",
                "followup_days": 7,
                "lab_followup_days": 5,
                "red_flags": [
                    "Sudden weight gain >3 lbs overnight or >5 lbs in a week",
                    "Worsening shortness of breath at rest or when lying flat (orthopnea)",
                    "Waking up gasping for air (paroxysmal nocturnal dyspnea)",
                    "Increasing lower extremity edema or abdominal swelling",
                    "Dizziness, lightheadedness, or syncope"
                ],
                "diet_lifestyle": [
                    "Strict sodium restriction <2,000 mg/day",
                    "Record daily morning weights in logbook",
                    "Fluid limit 1.5 - 2.0 Liters/day if volume overloaded",
                    "Avoid NSAIDs as they precipitate fluid retention and renal dysfunction"
                ]
            },
            {
                "guideline_id": "GL-AF-VTE-2024",
                "condition": "Atrial Fibrillation / Deep Vein Thrombosis / Anticoagulation",
                "organization": "CHEST / American College of Cardiology",
                "title": "Antithrombotic Therapy for VTE and Atrial Fibrillation: Discharge Safety Guidelines",
                "evidence_level": "Class I, Level of Evidence A",
                "content": (
                    "Patients discharged on oral anticoagulation (Warfarin or DOAC) require comprehensive bleeding and dosing safety education. "
                    "Concomitant antiplatelet or NSAID therapy substantially elevates catastrophic gastrointestinal and intracranial hemorrhage risk "
                    "and should be eliminated unless strictly indicated (e.g. recent coronary stenting with target INR 2.0-2.5 and co-prescribed PPI). "
                    "Anticoagulation clinic INR monitoring or DOAC adherence review required within 3 to 5 days for Warfarin or 14 days for DOACs. "
                    "Alcohol moderation and strict avoidance of unmonitored over-the-counter NSAIDs (ibuprofen, naproxen) or high-dose aspirin."
                ),
                "followup_specialty": "Cardiology",
                "followup_days": 7,
                "lab_followup_days": 4,
                "red_flags": [
                    "Unusual or prolonged bleeding from cuts or gums, recurrent epistaxis",
                    "Black tarry stools, coffee-ground emesis, or frank hematuria",
                    "Unexplained large hematomas or severe headache / neurological deficits",
                    "Unilateral leg swelling, pain, warmth, or sudden chest pain / dyspnea"
                ],
                "diet_lifestyle": [
                    "Maintain consistent dietary intake of Vitamin K foods if taking Warfarin",
                    "Absolute avoidance of OTC NSAIDs and anti-inflammatory supplements",
                    "Use soft toothbrush and electric razor to prevent mucosal bleeding",
                    "Carry anticoagulant medical alert wallet card at all times"
                ]
            },
            {
                "guideline_id": "GL-DM2-2024",
                "condition": "Type 2 Diabetes Mellitus / Hyperglycemia / Contrast Safety",
                "organization": "American Diabetes Association (ADA)",
                "title": "Standards of Care in Diabetes: Post-Hospitalization Transition and Renal Safety",
                "evidence_level": "Class I, Level of Evidence A",
                "content": (
                    "Discharge glycemic regimens must be reviewed prior to release. Metformin is contraindicated in patients with "
                    "severe renal impairment (eGFR <30 mL/min/1.73 m2) and must be withheld at the time of or prior to iodinated contrast procedures "
                    "and held for 48 hours post-procedure until eGFR confirms stable renal function to avert fatal lactic acidosis. "
                    "Self-monitoring of blood glucose (fasting target 80-130 mg/dL, postprandial <180 mg/dL) must be instituted. "
                    "Follow-up with Primary Care or Endocrinology within 10 to 14 days post-discharge."
                ),
                "followup_specialty": "Endocrinology",
                "followup_days": 10,
                "lab_followup_days": 7,
                "red_flags": [
                    "Blood glucose readings consistently >250 mg/dL or <70 mg/dL",
                    "Symptoms of hypoglycemia: diaphoresis, palpitations, shakiness, confusion",
                    "Nausea, vomiting, hyperventilation, or deep sighing respirations (lactic acidosis / DKA signs)",
                    "Non-healing foot ulcers, localized redness, or numbness in extremities"
                ],
                "diet_lifestyle": [
                    "Consistent carbohydrate meal plan with portion control",
                    "Daily foot inspection for skin breakdown or ulcers",
                    "Verify renal panel (eGFR/Cr) before restarting metformin after contrast imaging"
                ]
            },
            {
                "guideline_id": "GL-COPD-2024",
                "condition": "COPD Exacerbation / Chronic Obstructive Pulmonary Disease",
                "organization": "GOLD (Global Initiative for Chronic Obstructive Lung Disease)",
                "title": "Global Strategy for Prevention and Management of Acute COPD Exacerbation",
                "evidence_level": "Class I, Level of Evidence B",
                "content": (
                    "Post-exacerbation discharge management centers on optimizing inhaled bronchodilators (LABA/LAMA and ICS where indicated), "
                    "ensuring flawless inhaler technique, and completing tapering oral corticosteroids (prednisone 40 mg daily for 5 days total). "
                    "Theophylline requires therapeutic drug monitoring; concurrent use with CYP1A2 inhibitors (e.g. ciprofloxacin) is hazardous. "
                    "Pulmonary follow-up is recommended within 7 to 14 days. Smoking cessation counseling is mandatory."
                ),
                "followup_specialty": "Pulmonology",
                "followup_days": 7,
                "lab_followup_days": 10,
                "red_flags": [
                    "Increasing breathlessness unresponsive to rescue inhalers",
                    "Increased sputum volume, purulence, or tenacity",
                    "Cyanosis (bluish tint to lips or fingernails), confusion, or profound lethargy",
                    "Fever >101 F (38.3 C) or new thoracic chest pain"
                ],
                "diet_lifestyle": [
                    "Complete smoking cessation and avoid secondhand smoke/biomass exposure",
                    "Practice pursed-lip breathing and energy conservation techniques",
                    "Ensure adequate hydration to loosen airway secretions",
                    "Enroll in outpatient pulmonary rehabilitation program"
                ]
            },
            {
                "guideline_id": "GL-PNEUM-2024",
                "condition": "Community-Acquired Pneumonia / Sepsis Recovery",
                "organization": "Infectious Diseases Society of America (IDSA) / ATS",
                "title": "Clinical Practice Guideline for Management of Community-Acquired Pneumonia and Sepsis De-escalation",
                "evidence_level": "Class I, Level of Evidence A",
                "content": (
                    "Patients recovering from severe pneumonia or sepsis require full antimicrobial completion without premature cessation. "
                    "Fluoroquinolones (levofloxacin, moxifloxacin) exhibit cardiac electrophysiological effects and should not be combined with "
                    "other QT-prolonging antiarrhythmics like amiodarone due to fatal ventricular arrhythmia risk. "
                    "Clinical stability must be documented (temp <37.8 C, HR <100, RR <24, SpO2 >=92% on ambient air or baseline oxygen) prior to discharge. "
                    "Follow-up clinic visit scheduled in 7 to 10 days; follow-up chest radiography in 6 to 8 weeks for patients >50 or smokers."
                ),
                "followup_specialty": "Primary Care / Internal Medicine",
                "followup_days": 7,
                "lab_followup_days": 7,
                "red_flags": [
                    "Recurrence of high fever or rigors / shaking chills",
                    "Worsening chest pain on deep inspiration (pleurisy) or hemoptysis",
                    "Shortness of breath, rapid breathing, or oxygen saturation drop below 90%",
                    "Inability to tolerate oral medications or food due to vomiting"
                ],
                "diet_lifestyle": [
                    "High-calorie, protein-rich nutrition to recover from sepsis catabolism",
                    "Graduated ambulation with rest periods to avoid post-sepsis fatigue",
                    "Ensure Pneumococcal and annual Influenza vaccination upon recovery"
                ]
            },
            {
                "guideline_id": "GL-ACS-PCI-2023",
                "condition": "Acute Coronary Syndrome / Post-PCI Stent Placement",
                "organization": "ACC / AHA / SCAI",
                "title": "Guideline for Coronary Artery Revascularization and Dual Antiplatelet Therapy",
                "evidence_level": "Class I, Level of Evidence A",
                "content": (
                    "Post-PCI patients with drug-eluting stents require uninterrupted Dual Antiplatelet Therapy (DAPT: Aspirin + P2Y12 inhibitor) "
                    "for at least 6 to 12 months. Premature discontinuation is the strongest predictor of catastrophic stent thrombosis and myocardial infarction. "
                    "Omeprazole diminishes clopidogrel activation via CYP2C19 inhibition; pantoprazole is the preferred PPI. "
                    "High-intensity statin therapy (Atorvastatin 80 mg or Rosuvastatin 20-40 mg) must be continued indefinitely. "
                    "Cardiology outpatient visit within 7 to 14 days; cardiac rehabilitation referral before hospital discharge."
                ),
                "followup_specialty": "Cardiology",
                "followup_days": 7,
                "lab_followup_days": 14,
                "red_flags": [
                    "Recurrent chest pressure, tightness, squeezing radiating to jaw, neck, or left arm",
                    "Sudden shortness of breath, cold diaphoresis, or presyncope",
                    "Signs of significant bleeding: hematemesis, melena, profound bruising"
                ],
                "diet_lifestyle": [
                    "Strict Mediterranean heart-healthy diet low in saturated fats and refined sugars",
                    "Daily low-intensity walking starting with 10-15 minutes as tolerated",
                    "Never stop Aspirin or Clopidogrel without explicit cardiologist approval"
                ]
            },
            {
                "guideline_id": "GL-RA-DMARD-2023",
                "condition": "Rheumatoid Arthritis / Methotrexate Safety",
                "organization": "American College of Rheumatology (ACR)",
                "title": "Guideline for the Treatment of Rheumatoid Arthritis and DMARD Monitoring",
                "evidence_level": "Class I, Level of Evidence B",
                "content": (
                    "Low-dose oral Methotrexate is taken once weekly, never daily; daily dosing leads to fatal bone marrow suppression and mucositis. "
                    "Concurrent high-dose NSAIDs decrease methotrexate renal clearance and increase toxicity. Folic acid supplementation (1 mg daily or 5 mg weekly) "
                    "is required to mitigate gastrointestinal and mucosal side effects. Complete blood count, AST/ALT, and creatinine must be monitored at 2 to 4 weeks "
                    "initially. Outpatient rheumatology evaluation within 10 to 14 days."
                ),
                "followup_specialty": "Rheumatology",
                "followup_days": 10,
                "lab_followup_days": 7,
                "red_flags": [
                    "Unexplained mouth ulcers (stomatitis), severe sore throat, or fever",
                    "Bruising easily, petechiae, or spontaneous bleeding (thrombocytopenia)",
                    "Jaundice (yellowing of eyes/skin) or dark tea-colored urine",
                    "Dry nonproductive cough and progressive shortness of breath (methotrexate pneumonitis)"
                ],
                "diet_lifestyle": [
                    "Strict abstinence from alcohol while taking methotrexate",
                    "Always take Methotrexate on the EXACT same day each week",
                    "Take prescribed Folic Acid daily to protect healthy cells"
                ]
            },
            {
                "guideline_id": "GL-LIPID-STATIN-2023",
                "condition": "Atherosclerotic Cardiovascular Disease / Dyslipidemia",
                "organization": "ACC / AHA Multidisciplinary Expert Panel",
                "title": "Clinical Practice Guideline on the Management of Blood Cholesterol",
                "evidence_level": "Class I, Level of Evidence A",
                "content": (
                    "Statins are foundational for secondary cardiovascular risk reduction. Simvastatin and Lovastatin are extensively metabolized "
                    "by CYP3A4; strong CYP3A4 inhibitors like clarithromycin, erythromycin, ketoconazole, and protease inhibitors are contraindicated "
                    "with Simvastatin due to extreme rhabdomyolysis and acute renal failure risk. If strong CYP3A4 inhibitors are mandated, statin therapy "
                    "must be suspended or switched to pravastatin or rosuvastatin. Lipid panel recheck recommended within 6 to 12 weeks."
                ),
                "followup_specialty": "Primary Care / Internal Medicine",
                "followup_days": 14,
                "lab_followup_days": 14,
                "red_flags": [
                    "Unexplained diffuse muscle ache, severe muscle weakness, or tenderness",
                    "Dark brown or tea-colored urine (hallmark of myoglobinuria)",
                    "Severe abdominal pain or acute onset pruritus and jaundice"
                ],
                "diet_lifestyle": [
                    "Avoid grapefruit juice (>1 quart/day) when taking CYP3A4-metabolized statins",
                    "Maintain regular aerobic exercise and low-cholesterol diet"
                ]
            },
            {
                "guideline_id": "GL-CKD-KDIGO-2024",
                "condition": "Chronic Kidney Disease / CKD / Renal Impairment",
                "organization": "KDIGO (Kidney Disease: Improving Global Outcomes)",
                "title": "Clinical Practice Guideline for the Evaluation and Management of Chronic Kidney Disease",
                "evidence_level": "Class I, Level of Evidence A",
                "content": (
                    "Post-discharge CKD management requires close outpatient monitoring of eGFR, serum creatinine, "
                    "and serum electrolytes (potassium, bicarbonate) within 7 to 14 days. Avoid nephrotoxic agents "
                    "including NSAIDs and unmonitored contrast exposure. Maintain blood pressure target <120 mmHg systolic "
                    "using standardized office measurement. For patients on RAAS inhibitors (ACEi/ARB/MRA), recheck potassium "
                    "and renal function within 1 to 2 weeks of initiation or dose escalation; discontinue or reduce dose if "
                    "hyperkalemia >5.5 mEq/L or acute decline in eGFR >30% occurs."
                ),
                "followup_specialty": "Nephrology",
                "followup_days": 14,
                "lab_followup_days": 7,
                "red_flags": [
                    "Rapidly worsening lower extremity or periorbital edema",
                    "Decreased urine output (<500 mL in 24 hours) or anuria",
                    "Nausea, vomiting, metallic taste, or altered mental status (uremic signs)",
                    "Severe muscle weakness or palpitations (hyperkalemia symptoms)"
                ],
                "diet_lifestyle": [
                    "Avoid all over-the-counter NSAIDs (ibuprofen, naproxen) and nephrotoxic herbal supplements",
                    "Moderate dietary sodium intake (<2,000 mg/day)",
                    "Adjust dietary potassium intake based on serum potassium levels and physician advice",
                    "Maintain adequate hydration while adhering to fluid limits if concurrent heart failure"
                ]
            },
            {
                "guideline_id": "GL-HTN-ACC-2023",
                "condition": "Hypertension / Essential Hypertension / High Blood Pressure",
                "organization": "AHA / ACC",
                "title": "Guideline for the Prevention, Detection, Evaluation, and Management of High Blood Pressure in Adults",
                "evidence_level": "Class I, Level of Evidence A",
                "content": (
                    "Management of essential hypertension in post-discharge patients focuses on achieving guideline-directed blood pressure targets "
                    "(<130/80 mmHg). Adherence to prescribed antihypertensive therapy (ACEi, ARB, CCB, thiazide/loop diuretics, beta-blockers when indicated) "
                    "must be reinforced. Outpatient blood pressure check within 2 to 4 weeks. Instruct patient on home blood pressure log."
                ),
                "followup_specialty": "Primary Care / Internal Medicine",
                "followup_days": 14,
                "lab_followup_days": 10,
                "red_flags": [
                    "Systolic BP >180 mmHg or diastolic BP >120 mmHg (hypertensive urgency/crisis)",
                    "Severe headache, blurred vision, or chest pain with elevated BP",
                    "Lightheadedness, dizziness, or syncope (hypotension risk)"
                ],
                "diet_lifestyle": [
                    "DASH dietary pattern low in sodium (<2,000 mg/day)",
                    "Record daily home blood pressure measurements in morning and evening",
                    "Limit alcohol consumption and engage in regular physical activity as tolerated"
                ]
            }
        ]

        # Precompute inverted index and IDF weights
        self._build_index()

    def _tokenize(self, text: str) -> List[str]:
        words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())
        stop_words = {
            "the", "and", "for", "with", "that", "this", "from", "are", "was", "not",
            "have", "has", "had", "which", "after", "before", "clinical", "patient", "care"
        }
        return [w for w in words if w not in stop_words]

    def _build_index(self):
        num_docs = len(self.guidelines)
        self.doc_vectors = []
        df = Counter()

        doc_tokens = []
        for g in self.guidelines:
            full_text = f"{g['title']} {g['condition']} {g['content']} {' '.join(g['red_flags'])} {' '.join(g['diet_lifestyle'])}"
            tokens = self._tokenize(full_text)
            doc_tokens.append(tokens)
            unique_terms = set(tokens)
            for t in unique_terms:
                df[t] += 1

        # Calculate IDF: log((N + 1) / (DF + 1)) + 1
        self.idf = {term: math.log((num_docs + 1) / (count + 1)) + 1.0 for term, count in df.items()}

        # Compute TF-IDF vectors for guidelines
        for tokens in doc_tokens:
            tf = Counter(tokens)
            total = len(tokens) or 1
            vec = {}
            norm_sq = 0.0
            for term, count in tf.items():
                tfidf_val = (count / total) * self.idf.get(term, 1.0)
                vec[term] = tfidf_val
                norm_sq += tfidf_val * tfidf_val
            norm = math.sqrt(norm_sq) or 1.0
            # Normalized vector
            self.doc_vectors.append({t: v / norm for t, v in vec.items()})

    def retrieve(self, query: str, top_k: int = 2) -> List[Tuple[Dict[str, Any], float]]:
        """Grounded semantic retrieval scoring via TF-IDF cosine similarity."""
        query_tokens = self._tokenize(query)
        if not query_tokens:
            return [(self.guidelines[0], 0.5), (self.guidelines[1], 0.4)]

        q_tf = Counter(query_tokens)
        q_total = len(query_tokens)
        q_vec = {}
        norm_sq = 0.0
        for term, count in q_tf.items():
            idf_val = self.idf.get(term, 1.0)
            val = (count / q_total) * idf_val
            q_vec[term] = val
            norm_sq += val * val
        q_norm = math.sqrt(norm_sq) or 1.0
        q_norm_vec = {t: v / q_norm for t, v in q_vec.items()}

        scores = []
        for idx, doc_vec in enumerate(self.doc_vectors):
            dot_product = sum(weight * doc_vec.get(term, 0.0) for term, weight in q_norm_vec.items())
            scores.append((idx, dot_product))

        scores.sort(key=lambda x: x[1], reverse=True)
        results = []
        for idx, score in scores[:top_k]:
            results.append((self.guidelines[idx], round(score, 4)))
        return results

    def retrieve_guidelines(self, query: str, condition: Optional[str] = None, top_k: int = 3) -> List[GuidelineCitation]:
        combined_query = f"{condition or ''} {query}".strip()
        return self.get_citations(combined_query, top_k=top_k)

    def get_red_flags_for_condition(self, condition: str) -> List[str]:
        results = self.retrieve(condition, top_k=1)
        if results:
            return results[0][0].get("red_flags", [])
        return []

    def get_dietary_guidance_for_condition(self, condition: str) -> List[str]:
        results = self.retrieve(condition, top_k=1)
        if results:
            return results[0][0].get("diet_lifestyle", [])
        return []

    def get_citations(self, query: str, top_k: int = 2) -> List[GuidelineCitation]:
        from app.rag.engine import rag_engine
        search_results = rag_engine.search(query, top_k=top_k)
        citations = []
        for r in search_results:
            c = r.chunk
            citations.append(GuidelineCitation(
                guideline_id=c.chunk_id,
                title=f"{c.doc_name} [{c.version}]",
                organization=f"{c.organization} ({c.section}, p.{c.page})",
                evidence_level=c.evidence_level,
                recommendation=c.content[:280] + "...",
                relevance_score=r.rerank_score
            ))
        return citations
