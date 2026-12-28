import hashlib
import json
import logging
import re
from typing import Any, Optional
import numpy as np
from openai import OpenAI

from config import Config
from schemas.candidate_schema import ParsedResumeSchema
from schemas.company_schema import ParsedJobSchema

logger = logging.getLogger(__name__)

KNOWN_LANGUAGES = [
    "Python", "JavaScript", "TypeScript", "Java", "C++", "C#", "C", "Go", "Rust",
    "SQL", "Kotlin", "Swift", "Ruby", "PHP", "Scala", "R", "Dart", "Bash",
]

KNOWN_SKILLS = [
    "FastAPI", "Flask", "Django", "React", "Next.js", "Vue", "Angular", "Node.js",
    "Express", "Spring Boot", "PostgreSQL", "MySQL", "MongoDB", "Redis", "SQLite",
    "Docker", "Kubernetes", "AWS", "GCP", "Azure", "Terraform", "Git", "Linux",
    "TensorFlow", "PyTorch", "Scikit-learn", "LangGraph", "LangChain", "FAISS",
    "Pandas", "NumPy", "GraphQL", "REST", "Tailwind CSS", "CI/CD", "HTML", "CSS",
]

RESUME_SYSTEM_PROMPT = """You are a strict, deterministic structured resume parser.
You receive ONLY PII-redacted resume text. Never invent facts, grades, or skills not present in the text.
Return a single valid JSON object matching this exact schema:
{
  "cgpa": number | null,
  "college": string | null,
  "passout_year": integer | null,
  "programming_languages": [string],
  "skills": [string],
  "experience_years": number,
  "project_github_urls": [string],
  "achievements": [string],
  "resume_formatted_text": string
}"""

JD_SYSTEM_PROMPT = """You are a strict structured Job Description extractor.
Extract hard eligibility cutoffs and target technical skills strictly from the provided text.
Return a single valid JSON object matching this exact schema:
{
  "role": string | null,
  "min_cgpa": number,
  "allowed_grad_years": [integer],
  "min_exp_years": number,
  "target_skills": [string],
  "role_summary": string
}"""


def _extract_json_block(raw: str) -> dict[str, Any]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _deterministic_parse_resume(sanitized_text: str) -> ParsedResumeSchema:
    """Offline/fallback deterministic extractor when external LLM APIs are unavailable."""
    text = sanitized_text or ""
    lower = text.lower()

    cgpa: Optional[float] = None
    cgpa_match = re.search(
        r"(?:cgpa|gpa)\s*[:\-]?\s*(\d(?:\.\d{1,2})?)\s*(?:/\s*(?:10(?:\.0+)?|4(?:\.0+)?))?",
        text,
        re.IGNORECASE,
    )
    if cgpa_match:
        try:
            val = float(cgpa_match.group(1))
            if 0.0 <= val <= 10.0:
                cgpa = round(val, 2)
        except ValueError:
            pass

    passout_year: Optional[int] = None
    grad_match = re.search(
        r"(?:pass\s*-?\s*out|graduation|batch|class\s+of|expected)\s*[:\-]?\s*(20[2-3]\d)",
        text,
        re.IGNORECASE,
    )
    if grad_match:
        passout_year = int(grad_match.group(1))
    else:
        years = [int(y) for y in re.findall(r"\b(202[0-9]|203[0-5])\b", text)]
        if years:
            passout_year = max(years)

    college: Optional[str] = None
    for line in text.splitlines():
        if re.search(r"\b(university|institute|college|school of engineering|iit|nit|iiit|bits)\b", line, re.I):
            college = re.sub(r"\s+", " ", line).strip()[:200]
            break

    exp_years = 0.0
    exp_match = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience", text, re.I)
    if exp_match:
        exp_years = float(exp_match.group(1))
    else:
        intern_months = re.findall(r"(\d+)\s*(?:months?|mos?)\s+(?:intern|internship|experience)", text, re.I)
        if intern_months:
            exp_years = round(sum(int(m) for m in intern_months) / 12.0, 2)
        elif re.search(r"\bintern(ship)?\b", lower):
            exp_years = 0.5

    found_langs: list[str] = []
    for lang in KNOWN_LANGUAGES:
        escaped = re.escape(lang)
        pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])" if lang not in {"C++", "C#"} else rf"(?<![a-z0-9]){escaped}"
        if re.search(pattern, text, re.IGNORECASE):
            found_langs.append(lang)

    found_skills: list[str] = []
    for skill in KNOWN_SKILLS:
        if re.search(rf"(?<![a-z0-9]){re.escape(skill)}(?![a-z0-9])", text, re.IGNORECASE):
            found_skills.append(skill)

    achievements: list[str] = []
    for line in text.splitlines():
        if re.search(r"\b(winner|finalist|hackathon|rank|scholarship|award|certified|published)\b", line, re.I):
            cleaned_line = re.sub(r"^[\s•\-*]+", "", line).strip()
            if cleaned_line and len(cleaned_line) <= 220:
                achievements.append(cleaned_line)
            if len(achievements) >= 6:
                break

    summary = re.sub(r"\s+", " ", text).strip()[:2500]
    return ParsedResumeSchema(
        cgpa=cgpa,
        college=college,
        passout_year=passout_year,
        programming_languages=found_langs,
        skills=found_skills,
        experience_years=exp_years,
        project_github_urls=[],
        achievements=achievements,
        resume_formatted_text=summary,
    )


def _deterministic_parse_jd(jd_text: str, role_hint: Optional[str] = None) -> ParsedJobSchema:
    text = jd_text or ""
    min_cgpa = 0.0
    cgpa_match = re.search(r"(?:min(?:imum)?\s+)?cgpa\s*[:\-]?\s*(\d(?:\.\d{1,2})?)", text, re.I)
    if cgpa_match:
        min_cgpa = min(10.0, float(cgpa_match.group(1)))

    years = sorted({int(y) for y in re.findall(r"\b(202[0-9]|203[0-5])\b", text)})
    min_exp = 0.0
    exp_match = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", text, re.I)
    if exp_match:
        min_exp = float(exp_match.group(1))

    target_skills: list[str] = []
    for term in KNOWN_LANGUAGES + KNOWN_SKILLS:
        pattern = rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])" if term not in {"C++", "C#"} else rf"(?<![a-z0-9]){re.escape(term)}"
        if re.search(pattern, text, re.IGNORECASE) and term not in target_skills:
            target_skills.append(term)

    return ParsedJobSchema(
        role=role_hint,
        min_cgpa=min_cgpa,
        allowed_grad_years=years,
        min_exp_years=min_exp,
        target_skills=target_skills,
        role_summary=re.sub(r"\s+", " ", text).strip()[:1500],
    )


class LLMProvider:
    """
    Structured JSON parser (Groq primary -> OpenRouter fallback -> deterministic parser)
    and local SentenceTransformer embedding client.
    """

    _embedder = None
    _embedder_name: Optional[str] = None

    def _call_openai_compat(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        client = OpenAI(base_url=base_url, api_key=api_key, timeout=20.0)
        response = client.chat.completions.create(
            model=model,
            temperature=0.0,
            max_completion_tokens=4096,
            reasoning_effort="low",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        content = response.choices[0].message.content or "{}"
        return _extract_json_block(content)

    def _structured_extract(self, system_prompt: str, user_prompt: str) -> tuple[Optional[dict[str, Any]], str]:
        if Config.GROQ_API_KEY:
            try:
                data = self._call_openai_compat(
                    base_url="https://api.groq.com/openai/v1",
                    api_key=Config.GROQ_API_KEY,
                    model=Config.GROQ_MODEL,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                )
                return data, f"groq:{Config.GROQ_MODEL}"
            except Exception as exc:
                logger.warning("Groq structured extraction failed, falling back to OpenRouter: %s", exc)

        if Config.OPENROUTER_API_KEY:
            try:
                data = self._call_openai_compat(
                    base_url="https://openrouter.ai/api/v1",
                    api_key=Config.OPENROUTER_API_KEY,
                    model=Config.OPENROUTER_MODEL,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                )
                return data, f"openrouter:{Config.OPENROUTER_MODEL}"
            except Exception as exc:
                logger.warning("OpenRouter structured extraction failed, using deterministic fallback: %s", exc)

        return None, "deterministic_fallback"

    def parse_resume(self, sanitized_text: str) -> tuple[ParsedResumeSchema, str]:
        """Parse PII-stripped resume text into strict ParsedResumeSchema."""
        raw, provider_used = self._structured_extract(
            RESUME_SYSTEM_PROMPT,
            f"Sanitized Resume Text:\n\n{sanitized_text[:12000]}",
        )
        if raw is not None:
            try:
                parsed = ParsedResumeSchema.model_validate(raw)
                return parsed, provider_used
            except Exception as exc:
                logger.warning("Schema validation failed on LLM output (%s): %s", provider_used, exc)

        return _deterministic_parse_resume(sanitized_text), "deterministic_fallback"

    def parse_job_description(self, jd_text: str, role_hint: Optional[str] = None) -> tuple[ParsedJobSchema, str]:
        """Parse job description into strict ParsedJobSchema."""
        raw, provider_used = self._structured_extract(
            JD_SYSTEM_PROMPT,
            f"Role Title: {role_hint or 'Unspecified'}\n\nJob Description:\n{jd_text[:10000]}",
        )
        if raw is not None:
            try:
                parsed = ParsedJobSchema.model_validate(raw)
                if role_hint and not parsed.role:
                    parsed.role = role_hint
                return parsed, provider_used
            except Exception as exc:
                logger.warning("JD schema validation failed on LLM output (%s): %s", provider_used, exc)

        return _deterministic_parse_jd(jd_text, role_hint=role_hint), "deterministic_fallback"

    @classmethod
    def _load_embedder(cls):
        if cls._embedder is not None:
            return cls._embedder
        if not (Config.EMBEDDING_MODEL or Config.EMBEDDING_FALLBACK_MODEL):
            return None
        try:
            import socket
            from sentence_transformers import SentenceTransformer

            def _hf_reachable() -> bool:
                try:
                    socket.getaddrinfo("huggingface.co", 443)
                    return True
                except OSError:
                    return False

            online = _hf_reachable()
            for candidate_model in (Config.EMBEDDING_MODEL, Config.EMBEDDING_FALLBACK_MODEL):
                if not candidate_model:
                    continue
                try:
                    cls._embedder = SentenceTransformer(candidate_model, local_files_only=True)
                    cls._embedder_name = candidate_model
                    return cls._embedder
                except Exception:
                    if online:
                        try:
                            cls._embedder = SentenceTransformer(candidate_model)
                            cls._embedder_name = candidate_model
                            return cls._embedder
                        except Exception as exc:
                            logger.warning("Could not load embedding model %s: %s", candidate_model, exc)
        except Exception as exc:
            logger.warning("SentenceTransformer import failed: %s", exc)
        return None

    @staticmethod
    def _deterministic_hash_embed(texts: list[str], dim: int = 384) -> np.ndarray:
        """Deterministic offline fallback projection when no local SentenceTransformer weights are cached."""
        vectors = np.zeros((len(texts), dim), dtype=np.float32)
        for row_idx, text in enumerate(texts):
            tokens = re.findall(r"[a-z0-9+#.]+", (text or "").lower())
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "big") % dim
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vectors[row_idx, idx] += sign
            norm = np.linalg.norm(vectors[row_idx])
            if norm > 0:
                vectors[row_idx] /= norm
        return vectors

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        """Return L2-normalized float32 embeddings for a list of text chunks."""
        clean_texts = [t if (t and t.strip()) else "empty" for t in texts]
        model = self._load_embedder()
        if model is not None:
            arr = model.encode(clean_texts, normalize_embeddings=True, convert_to_numpy=True)
            return np.asarray(arr, dtype=np.float32)
        return self._deterministic_hash_embed(clean_texts)
