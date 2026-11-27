import logging
from typing import Optional, Dict, Any, List
from app.config import settings

logger = logging.getLogger("clinical_discharge.llm_service")

class LLMService:
    """
    Groq LLM Service Wrapper supporting Qwen 3.8-27B (qwen/qwen3.8-27b).
    Provides structured clinical reasoning, narrative synthesis, and resilient fallback.
    """

    def __init__(self):
        self.client = None
        self.model = settings.GROQ_MODEL
        self.enabled = bool(settings.GROQ_API_KEY)
        
        if self.enabled:
            try:
                import groq
                self.client = groq.Groq(api_key=settings.GROQ_API_KEY)
                logger.info(f"LLMService initialized with Groq model: {self.model}")
            except Exception as e:
                logger.warning(f"Groq client initialization deferred: {e}")

    def is_available(self) -> bool:
        return self.client is not None and self.enabled

    def complete(
        self, 
        prompt: str, 
        system_prompt: str = "You are an expert clinical hospitalist physician and clinical pharmacologist.",
        temperature: float = 0.2,
        max_tokens: int = 1024
    ) -> Optional[str]:
        """Generates completion using Groq Qwen model with graceful fallback."""
        if not self.is_available():
            return None

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning(f"Groq LLM call error ({type(e).__name__}): {e}. Using deterministic clinical pipeline.")
            return None

    def synthesize_clinical_summary(
        self,
        patient_name: str,
        mrn: str,
        age_gender: str,
        diagnoses: List[str],
        procedures: List[str],
        interactions: List[Dict[str, Any]],
        guidelines: List[str]
    ) -> Optional[str]:
        """Generates an executive clinical discharge brief using Qwen."""
        prompt = (
            f"Generate a concise, professional clinical hospital course narrative for discharge documentation.\n"
            f"Patient: {patient_name} (MRN: {mrn}, {age_gender})\n"
            f"Diagnoses: {', '.join(diagnoses)}\n"
            f"Inpatient Procedures: {', '.join(procedures)}\n"
            f"Identified Drug Interactions: {len(interactions)} flagged\n"
            f"Care Guidelines Applied: {', '.join(guidelines[:2])}\n\n"
            f"Write 2 clear, formal paragraphs: Hospital Course and Clinical Discharge Recommendation. Do not include markdown headers or greetings."
        )
        return self.complete(prompt, temperature=0.1, max_tokens=400)

llm_service = LLMService()
