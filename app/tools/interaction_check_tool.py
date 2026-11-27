import logging
import re
from typing import List, Dict, Any, Optional
from itertools import combinations
from app.models.schemas import DrugInteraction

logger = logging.getLogger("clinical_discharge.tools.interaction")

class InteractionCheckTool:
    """
    Evidence-based clinical pharmacology interaction check tool.
    Detects drug-drug interactions, contraindications, mechanism, risk, and recommended clinical management.
    """

    def __init__(self):
        # Comprehensive pharmacology interaction rule database
        self.rules: List[Dict[str, Any]] = [
            {
                "drugs": ("lisinopril", "spironolactone"),
                "severity": "MODERATE",
                "alert_level": "WARNING",
                "mechanism": "Combined inhibition of the renin-angiotensin-aldosterone axis reduces urinary potassium excretion while delivering guideline-directed medical therapy (GDMT) mortality benefit in HFrEF.",
                "clinical_risk": "Risk of hyperkalemia and renal insufficiency, particularly with dehydration or baseline renal impairment. NOT contraindicated in the absence of documented severe hyperkalemia.",
                "recommended_action": "Standard GDMT for heart failure with reduced ejection fraction. Maintain therapy and monitor serum potassium and renal function (Cr/eGFR) within 3 to 7 days post-discharge. Counsel on avoiding high-potassium supplements."
            },
            {
                "drugs": ("spironolactone", "potassium chloride"),
                "severity": "MAJOR",
                "alert_level": "WARNING",
                "mechanism": "Concurrent administration of mineralocorticoid receptor antagonist with exogenous oral potassium supplementation.",
                "clinical_risk": "Elevated risk of hyperkalemia. Concomitant loop diuretic (e.g. Furosemide) induces kaliuresis which may offset potassium retention, but close surveillance is mandatory. Not an absolute contraindication unless serum potassium >= 5.2 mEq/L.",
                "recommended_action": "Re-evaluate the necessity of oral potassium supplementation while on spironolactone. Monitor serum potassium within 48 to 72 hours. Hold potassium supplement if serum potassium >= 5.0 mEq/L."
            },
            {
                "drugs": ("lisinopril", "potassium chloride"),
                "severity": "MODERATE",
                "alert_level": "WARNING",
                "mechanism": "ACE inhibition decreases aldosterone release, reducing urinary potassium elimination while exogenous potassium is supplied.",
                "clinical_risk": "Increased potassium load with potential for hyperkalemia; mitigated by concurrent loop diuretics.",
                "recommended_action": "Monitor serum electrolytes within 3 to 7 days. Reassess continued requirement for oral potassium supplementation once diuretic regimen is stabilized."
            },
            {
                "drugs": ("warfarin", "aspirin"),
                "severity": "MAJOR",
                "alert_level": "WARNING",
                "mechanism": "Combined inhibition of vitamin K-dependent clotting factors and irreversible platelet COX-1 inhibition.",
                "clinical_risk": "Significantly elevated major hemorrhagic risk, upper gastrointestinal bleeding, intracranial hemorrhage.",
                "recommended_action": "Re-evaluate dual antithrombotic indication. If clinically mandated (e.g. recent PCI), add gastroprotection (PPI) and target strict INR 2.0-2.5."
            },
            {
                "drugs": ("warfarin", "ibuprofen"),
                "severity": "CONTRAINDICATED",
                "alert_level": "CRITICAL",
                "mechanism": "NSAID-induced gastric mucosal injury and reversible platelet inhibition combined with systemic anticoagulation.",
                "clinical_risk": "High risk of severe, potentially fatal gastrointestinal ulceration and hemorrhage.",
                "recommended_action": "Discontinue NSAID (Ibuprofen). Substitute with Acetaminophen (max 2g/day) or topical analgesic for pain control."
            },
            {
                "drugs": ("apixaban", "ibuprofen"),
                "severity": "CONTRAINDICATED",
                "alert_level": "CRITICAL",
                "mechanism": "Direct factor Xa inhibition combined with NSAID-induced platelet dysfunction and gastric mucosal erosion.",
                "clinical_risk": "Substantially heightened risk of major gastrointestinal and systemic bleeding.",
                "recommended_action": "Avoid co-prescription. Discontinue ibuprofen; substitute with acetaminophen or alternative non-NSAID analgesic."
            },
            {
                "drugs": ("rivaroxaban", "ibuprofen"),
                "severity": "CONTRAINDICATED",
                "alert_level": "CRITICAL",
                "mechanism": "Direct factor Xa inhibition combined with NSAID-induced platelet dysfunction and gastric mucosal damage.",
                "clinical_risk": "Severe risk of gastrointestinal and systemic bleeding.",
                "recommended_action": "Discontinue ibuprofen. Use non-NSAID analgesics."
            },
            {
                "drugs": ("aspirin", "ibuprofen"),
                "severity": "MODERATE",
                "alert_level": "WARNING",
                "mechanism": "Ibuprofen competitively blocks aspirin's irreversible acetylation of platelet COX-1 active site.",
                "clinical_risk": "Loss of aspirin's cardioprotective antiplatelet effect and increased GI toxicity.",
                "recommended_action": "Separate dosing: take immediate-release aspirin >= 30 min before ibuprofen or >= 8 hours after, or switch pain reliever."
            },
            {
                "drugs": ("metformin", "iodinated contrast"),
                "severity": "MAJOR",
                "alert_level": "CRITICAL",
                "mechanism": "Contrast-induced nephropathy impairs renal clearance of metformin, accumulating biguanide.",
                "clinical_risk": "Lactic acidosis (rare but high mortality rate ~30-50%).",
                "recommended_action": "Hold Metformin at time of or prior to iodinated contrast procedure and withhold for 48 hours post-procedure until eGFR confirms normal renal function."
            },
            {
                "drugs": ("levofloxacin", "amiodarone"),
                "severity": "CONTRAINDICATED",
                "alert_level": "CRITICAL",
                "mechanism": "Additive prolongation of the cardiac ventricular repolarization period (QTc interval).",
                "clinical_risk": "High risk of Torsades de Pointes (polymorphic ventricular tachycardia) and ventricular fibrillation.",
                "recommended_action": "Do NOT co-prescribe. Switch antibiotic to non-QTc prolonging agent (e.g. Cefepime, Ceftriaxone, or Amoxicillin/Clavulanate)."
            },
            {
                "drugs": ("clopidogrel", "omeprazole"),
                "severity": "MAJOR",
                "alert_level": "WARNING",
                "mechanism": "Omeprazole competitively inhibits hepatic CYP2C19, blocking metabolic bioactivation of clopidogrel prodrug into active thiol metabolite.",
                "clinical_risk": "Diminished antiplatelet responsiveness, stent thrombosis, recurrent acute coronary syndromes or stroke.",
                "recommended_action": "Switch Omeprazole to Pantoprazole (minimal CYP2C19 inhibition) or an H2 receptor antagonist (Famotidine)."
            },
            {
                "drugs": ("theophylline", "ciprofloxacin"),
                "severity": "CONTRAINDICATED",
                "alert_level": "CRITICAL",
                "mechanism": "Potent inhibition of CYP1A2-mediated theophylline clearance by fluoroquinolone ciprofloxacin.",
                "clinical_risk": "Marked increase (2- to 3-fold) in serum theophylline levels leading to seizures, lethal arrhythmias, and metabolic collapse.",
                "recommended_action": "Avoid combination. Choose an alternative non-quinolone antibiotic, or if necessary, reduce theophylline dose by 50-70% and monitor serum levels daily."
            },
            {
                "drugs": ("methotrexate", "naproxen"),
                "severity": "MAJOR",
                "alert_level": "CRITICAL",
                "mechanism": "NSAIDs inhibit renal prostaglandins and compete for tubular secretion, decreasing methotrexate clearance.",
                "clinical_risk": "Severe methotrexate toxicity, severe bone marrow suppression, pancytopenia, hepatotoxicity, and mucositis.",
                "recommended_action": "Avoid NSAIDs during high or moderate dose methotrexate therapy. Use alternative analgesics (acetaminophen) and monitor CBC and renal profile."
            },
            {
                "drugs": ("simvastatin", "clarithromycin"),
                "severity": "CONTRAINDICATED",
                "alert_level": "CRITICAL",
                "mechanism": "Clarithromycin is a potent CYP3A4 inhibitor, markedly increasing systemic exposure to simvastatin lactone.",
                "clinical_risk": "Severe myopathy, rhabdomyolysis with massive myoglobinuria, and secondary acute tubular necrosis/renal failure.",
                "recommended_action": "Suspend Simvastatin temporarily during Clarithromycin therapy, or substitute antibiotic with Azithromycin (no significant CYP3A4 inhibition)."
            },
            {
                "drugs": ("atorvastatin", "clarithromycin"),
                "severity": "MAJOR",
                "alert_level": "WARNING",
                "mechanism": "CYP3A4 inhibition by clarithromycin raises atorvastatin plasma concentrations.",
                "clinical_risk": "Increased risk of myalgia, elevated CK, and myopathy.",
                "recommended_action": "Limit atorvastatin to 20 mg daily or temporarily pause statin during antibiotic course."
            },
            {
                "drugs": ("digoxin", "amiodarone"),
                "severity": "MAJOR",
                "alert_level": "WARNING",
                "mechanism": "P-glycoprotein inhibition and decreased renal/non-renal clearance of digoxin.",
                "clinical_risk": "Digoxin toxicity: severe bradycardia, AV block, visual halos, nausea.",
                "recommended_action": "Reduce digoxin maintenance dose by 50% when initiating amiodarone and monitor digoxin serum levels closely."
            },
            {
                "drugs": ("fluoxetine", "tramadol"),
                "severity": "MAJOR",
                "alert_level": "WARNING",
                "mechanism": "Additive serotonergic activity and CYP2D6 inhibition.",
                "clinical_risk": "Serotonin syndrome, lowered seizure threshold, and reduced analgesic efficacy.",
                "recommended_action": "Avoid concurrent use or monitor for serotonin toxicity (tremor, hyperreflexia, agitation)."
            }
        ]

    def _normalize_name(self, name: str) -> str:
        """Strip formulation tokens, salts, and units to obtain base active substance."""
        clean = name.lower().strip()
        # Remove numbers and units like 20 mg, 20 meq, 500 mcg
        clean = re.sub(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|meq|g|ml|tablets?|capsules?|puffs?)\b", "", clean)
        # Remove route and frequency words
        clean = re.sub(r"\b(oral|po|iv|subq|inhalation|topical|once|daily|bid|tid|qid|weekly|prn|as needed|at bedtime|in evening)\b", "", clean)
        # Strip common salts (except potassium when standing as potassium chloride)
        clean = re.sub(r"\b(hydrochloride|hcl|succinate|tartrate|besylate|calcium|sodium carbonate|extended release|er|xr|xl)\b", "", clean)
        # Clean extra spaces
        return re.sub(r"\s+", " ", clean).strip()

    def check_pair(self, drug_a: str, drug_b: str) -> Optional[DrugInteraction]:
        a = self._normalize_name(drug_a)
        b = self._normalize_name(drug_b)

        for rule in self.rules:
            r_a, r_b = rule["drugs"]
            if (r_a in a and r_b in b) or (r_a in b and r_b in a):
                return DrugInteraction(
                    drug_a=drug_a,
                    drug_b=drug_b,
                    severity=rule["severity"],
                    mechanism=rule["mechanism"],
                    clinical_risk=rule["clinical_risk"],
                    recommended_action=rule["recommended_action"],
                    alert_level=rule["alert_level"]
                )
        return None

    def check_drug_lab_interactions(self, medication_names: List[str], labs: Dict[str, float] = None) -> List[DrugInteraction]:
        """Check for Drug-Laboratory contraindications based on real clinical lab values."""
        if not labs:
            return []
        
        lab_interactions = []
        normalized = [self._normalize_name(m) for m in medication_names]

        # 1. Hyperkalemia Check: Potassium >= 5.2 mEq/L
        pot = labs.get("potassium")
        if pot and pot >= 5.2:
            for idx, norm_name in enumerate(normalized):
                if any(k in norm_name for k in ["spironolactone", "eplerenone", "potassium chloride", "lisinopril", "enalapril", "losartan"]):
                    lab_interactions.append(DrugInteraction(
                        drug_a=medication_names[idx],
                        drug_b=f"Serum Potassium {pot} mEq/L (Hyperkalemia)",
                        severity="CONTRAINDICATED",
                        mechanism="Active hyperkalemia severely exacerbated by potassium-sparing agent or exogenous supplementation.",
                        clinical_risk="Cardiac conduction blocks, ventricular fibrillation, and sudden asystolic arrest.",
                        recommended_action="Hold potassium-elevating agents immediately until serum potassium stabilizes below 5.0 mEq/L.",
                        alert_level="CRITICAL"
                    ))

        # 2. Severe Renal Impairment Check: eGFR < 30 mL/min
        egfr = labs.get("egfr")
        if egfr and egfr < 30.0:
            for idx, norm_name in enumerate(normalized):
                if "metformin" in norm_name:
                    lab_interactions.append(DrugInteraction(
                        drug_a=medication_names[idx],
                        drug_b=f"eGFR {egfr} mL/min (Stage 4/5 CKD)",
                        severity="CONTRAINDICATED",
                        mechanism="Profoundly impaired renal elimination causes systemic biguanide accumulation.",
                        clinical_risk="Metformin-associated lactic acidosis with profound metabolic acidosis and shock.",
                        recommended_action="Discontinue Metformin immediately. Switch to insulin or renal-adjusted linagliptin.",
                        alert_level="CRITICAL"
                    ))

        return lab_interactions

    def check_allergy_contraindications(self, medication_names: List[str], allergies: List[str] = None) -> List[DrugInteraction]:
        """Check for direct drug-allergy contraindications (e.g. Penicillin allergy + Amoxicillin/Clavulanate)."""
        if not allergies:
            return []
        
        allergy_interactions = []
        normalized_meds = [self._normalize_name(m) for m in medication_names]
        allergy_text = " ".join(allergies).lower()

        # Ignore documented negatives
        if any(neg in allergy_text for neg in ["nkda", "no known", "denies"]):
            return []

        if "penicillin" in allergy_text or "amoxicillin" in allergy_text:
            for idx, norm_name in enumerate(normalized_meds):
                if any(p in norm_name for p in ["amoxicillin", "clavulanate", "augmentin", "ampicillin", "piperacillin", "penicillin"]):
                    allergy_interactions.append(DrugInteraction(
                        drug_a=medication_names[idx],
                        drug_b=f"Documented Allergy: Penicillin",
                        severity="CONTRAINDICATED",
                        mechanism="Beta-lactam core cross-reactivity triggers IgE-mediated type I hypersensitivity.",
                        clinical_risk="Life-threatening anaphylaxis, acute bronchospasm, angioedema, and circulatory collapse.",
                        recommended_action="CONTRAINDICATED. Discontinue penicillin-class antibiotic immediately. Switch to an alternative non-cross-reactive class (e.g., macrolide, fluoroquinolone, or aztreonam).",
                        alert_level="CRITICAL"
                    ))

        if "sulfa" in allergy_text or "sulfonamide" in allergy_text:
            for idx, norm_name in enumerate(normalized_meds):
                if any(s in norm_name for s in ["bactrim", "sulfamethoxazole", "trimethoprim-sulfamethoxazole", "septra"]):
                    allergy_interactions.append(DrugInteraction(
                        drug_a=medication_names[idx],
                        drug_b=f"Documented Allergy: Sulfonamides",
                        severity="CONTRAINDICATED",
                        mechanism="Sulfonamide arylamine hapten triggers severe hypersensitivity reactions.",
                        clinical_risk="Severe cutaneous adverse reactions (Stevens-Johnson syndrome / TEN) or systemic anaphylaxis.",
                        recommended_action="CONTRAINDICATED. Discontinue sulfonamide antibiotic immediately. Choose non-sulfa antimicrobial.",
                        alert_level="CRITICAL"
                    ))

        return allergy_interactions

    def check_medication_list(
        self, 
        medication_names: List[str] = None, 
        labs: Dict[str, float] = None, 
        allergies: List[str] = None,
        medications: List[str] = None, 
        drugs: List[str] = None
    ) -> List[DrugInteraction]:
        """Check all pairwise combinations among a list of medications, drug-lab interactions, and allergy contraindications."""
        med_list = medication_names or medications or drugs or []
        interactions: List[DrugInteraction] = []
        seen_pairs = set()

        # 1. Check unique pairs
        for med_a, med_b in combinations(med_list, 2):
            interaction = self.check_pair(med_a, med_b)
            if interaction:
                pair_key = tuple(sorted([interaction.drug_a.lower(), interaction.drug_b.lower()]))
                if pair_key not in seen_pairs:
                    seen_pairs.add(pair_key)
                    interactions.append(interaction)

        # 2. Check drug-lab interactions
        if labs:
            interactions.extend(self.check_drug_lab_interactions(med_list, labs))

        # 3. Check for incomplete laboratory status when potassium-altering drugs are prescribed
        has_potassium_altering = any(
            any(k in self._normalize_name(m) for k in ["spironolactone", "eplerenone", "potassium chloride", "lisinopril", "enalapril", "losartan"])
            for m in med_list
        )
        if has_potassium_altering and (not labs or labs.get("potassium") is None):
            interactions.append(DrugInteraction(
                drug_a="Potassium-Altering Regimen (ACEi / MRA / KCl)",
                drug_b="Serum Potassium (Lab Missing)",
                severity="MODERATE",
                mechanism="Patient is prescribed potassium-altering medications without discharge serum potassium documented.",
                clinical_risk="Patient-specific risk assessment incomplete: Serum potassium not documented in record. Baseline electrolyte panel required.",
                recommended_action="Obtain baseline Basic Metabolic Panel (BMP) including serum potassium and creatinine within 48-72 hours of discharge.",
                alert_level="WARNING"
            ))

        # 4. Check allergy contraindications
        if allergies:
            interactions.extend(self.check_allergy_contraindications(med_list, allergies))

        return interactions
