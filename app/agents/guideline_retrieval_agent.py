import logging
from typing import Dict, Any, List
from app.agents.base_agent import BaseAgent
from app.pipeline.state import PatientRecordState
from app.tools.guideline_rag_tool import GuidelineRAGTool
from app.models.schemas import GuidelineCitation

class GuidelineRetrievalAgent(BaseAgent):
    """
    Agent 3: Guideline Retrieval Agent
    Executes grounded Retrieval-Augmented Generation (RAG) over clinical care guidelines.
    Extracts evidence-based discharge monitoring rules, emergency red flags,
    dietary/lifestyle guidance, and optimal follow-up scheduling intervals.
    """

    def __init__(self, rag_tool: GuidelineRAGTool = None):
        super().__init__(
            name="Guideline Retrieval Agent",
            role_description="Performs semantic RAG over care guidelines to retrieve clinical protocols, red flags, and timing rules.",
            step_number=3
        )
        self.rag_tool = rag_tool or GuidelineRAGTool()

    def process(self, state: PatientRecordState) -> PatientRecordState:
        # Build query focusing on verified active diagnoses and medications
        diag_terms = [d.description for d in state.diagnoses]
        med_terms = [m.name for m in state.extracted_medications]
        query = f"{' '.join(diag_terms)} {' '.join(med_terms[:4])}".strip()
        if not query:
            query = state.raw_case_text[:200]

        # Execute semantic retrieval for candidate pool
        candidates = self.rag_tool.retrieve(query, top_k=6)

        # Full clinical text for diagnosis-aware validation
        diag_text = " ".join([d.description.lower() for d in state.diagnoses])
        diag_codes = " ".join([d.code.lower() for d in state.diagnoses if d.code])
        med_text = " ".join([m.name.lower() for m in state.extracted_medications])
        full_clinical = f"{diag_text} {diag_codes} {med_text} {state.raw_case_text[:400].lower()}"

        # Diagnosis-aware condition predicate mapping
        def is_guideline_applicable(gid: str) -> bool:
            if gid == "GL-HF-2023":
                return any(k in full_clinical for k in ["heart failure", "chf", "i50", "cardiomyopathy", "hfref", "hfpef", "ejection fraction"])
            elif gid == "GL-CKD-KDIGO-2024":
                return any(k in full_clinical for k in ["chronic kidney", "ckd", "n18", "renal", "nephropathy", "kidney disease"])
            elif gid == "GL-HTN-ACC-2023":
                return any(k in full_clinical for k in ["hypertension", "htn", "i10", "high blood pressure"])
            elif gid == "GL-COPD-2024":
                return any(k in full_clinical for k in ["copd", "chronic obstructive", "j44", "emphysema", "chronic bronchitis"])
            elif gid == "GL-DM2-2024":
                return any(k in full_clinical for k in ["diabetes", "dm2", "t2dm", "e11", "hyperglycemia", "metformin"])
            elif gid == "GL-AF-VTE-2024":
                return any(k in full_clinical for k in ["atrial fibrillation", "afib", "i48", "dvt", "thrombosis", "embolism", "warfarin", "apixaban", "rivaroxaban"])
            elif gid == "GL-PNEUM-2024":
                return any(k in full_clinical for k in ["pneumonia", "j18", "sepsis", "respiratory infection"])
            elif gid == "GL-ACS-PCI-2023":
                return any(k in full_clinical for k in ["acute coronary", "stemi", "nstemi", "i21", "pci", "stent", "myocardial infarction"])
            elif gid == "GL-RA-DMARD-2023":
                return any(k in full_clinical for k in ["rheumatoid", "m06", "arthritis", "methotrexate"])
            elif gid == "GL-LIPID-STATIN-2023":
                return any(k in full_clinical for k in ["hyperlipidemia", "e78", "dyslipidemia", "cholesterol", "statin", "atorvastatin"])
            return True

        # Filter candidates based on clinical applicability and relevance threshold
        matches = []
        for guide_chunk, score in candidates:
            gid = guide_chunk.get("guideline_id", "")
            if is_guideline_applicable(gid) and score >= 0.05:
                matches.append((guide_chunk, score))
            if len(matches) >= 3:
                break

        # Fallback if no specific guideline passed filter
        if not matches and candidates:
            matches = [candidates[0]]

        citations: List[GuidelineCitation] = []
        instructions: List[str] = []
        red_flags: List[str] = []
        lifestyle_advice: List[str] = []
        followup_days_map: Dict[str, int] = {}

        for guide_chunk, score in matches:
            citations.append(GuidelineCitation(
                guideline_id=guide_chunk["guideline_id"],
                title=guide_chunk["title"],
                organization=guide_chunk["organization"],
                evidence_level=guide_chunk["evidence_level"],
                recommendation=guide_chunk["content"],
                relevance_score=score
            ))

            instructions.append(f"[{guide_chunk['organization']}] {guide_chunk['content']}")
            
            for rf in guide_chunk.get("red_flags", []):
                if rf not in red_flags:
                    red_flags.append(rf)

            for ls in guide_chunk.get("diet_lifestyle", []):
                if ls not in lifestyle_advice:
                    lifestyle_advice.append(ls)

            spec = guide_chunk.get("followup_specialty", "Primary Care / Internal Medicine")
            days = guide_chunk.get("followup_days", 7)
            followup_days_map[spec] = days

            # Check if lab follow-up is also required
            if "lab_followup_days" in guide_chunk:
                followup_days_map["Laboratory Services"] = guide_chunk["lab_followup_days"]

        # Ensure general physician follow-up exists
        if "Primary Care / Internal Medicine" not in followup_days_map:
            followup_days_map["Primary Care / Internal Medicine"] = 14

        state.retrieved_guidelines = citations
        state.care_instructions = instructions
        state.red_flag_warnings = red_flags
        state.dietary_lifestyle_advice = lifestyle_advice
        state.recommended_followup_days = followup_days_map

        return state

    def _summarize_output(self, state: PatientRecordState) -> Dict[str, Any]:
        return {
            "guidelines_retrieved_count": len(state.retrieved_guidelines),
            "guideline_ids": [c.guideline_id for c in state.retrieved_guidelines],
            "red_flag_count": len(state.red_flag_warnings),
            "recommended_followup_specialties": list(state.recommended_followup_days.keys())
        }
