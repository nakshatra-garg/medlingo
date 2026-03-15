"""
ASI-1 Integration Engine for MedLingo AI.
Handles all interactions with ASI-1 for medical NLP tasks.
"""

import httpx
import json
import os
from typing import Optional

ASI1_API_URL = os.getenv("ASI1_API_URL", "https://api.asi1.ai/v1/chat/completions")
ASI1_API_KEY = os.getenv("ASI1_API_KEY", "")


async def _call_asi1(system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
    """Make a call to ASI-1 API."""
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            ASI1_API_URL,
            headers={
                "Authorization": f"Bearer {ASI1_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "asi1-mini",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
                "max_tokens": 4096,
            },
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


async def extract_medical_entities(report_text: str) -> dict:
    """
    Extract medical entities from report text using ASI-1.
    Returns structured data: diagnoses, medications, lab values, procedures.
    """
    system_prompt = """You are a medical NLP assistant specialized in extracting
    structured information from medical reports. You extract entities accurately
    without making diagnostic claims. Return valid JSON only."""

    user_prompt = f"""Extract all medical entities from this report and return as JSON:

Report:
{report_text}

Return JSON with these keys:
{{
    "lab_values": [
        {{"name": "...", "value": "...", "unit": "...", "reference_range": "..."}}
    ],
    "diagnoses": ["..."],
    "medications": [
        {{"name": "...", "dosage": "...", "frequency": "...", "purpose": "..."}}
    ],
    "procedures": ["..."],
    "follow_up": ["..."]
}}"""

    result = await _call_asi1(system_prompt, user_prompt, temperature=0.1)

    try:
        # Try to parse JSON from the response
        # Handle cases where ASI-1 wraps JSON in markdown code blocks
        cleaned = result.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1]
            cleaned = cleaned.rsplit("```", 1)[0]
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return {"raw_extraction": result, "lab_values": [], "diagnoses": [], "medications": []}


async def assess_clinical_significance(
    entities: dict,
    patient_age: Optional[int] = None,
    patient_gender: Optional[str] = None,
) -> list:
    """
    Assess clinical significance of extracted findings using ASI-1.
    Returns list of findings with severity levels.
    """
    system_prompt = """You are a clinical assessment assistant. Given medical findings,
    assess their clinical significance WITHOUT making diagnoses. Classify each as:
    - normal: within expected range
    - attention: borderline or mildly abnormal, worth discussing with doctor
    - urgent: significantly abnormal, should consult doctor soon

    Always include a suggested question the patient should ask their doctor.
    Return valid JSON only."""

    context = ""
    if patient_age:
        context += f"Patient age: {patient_age}. "
    if patient_gender:
        context += f"Patient gender: {patient_gender}. "

    user_prompt = f"""{context}

Assess these medical findings and return JSON array:
{json.dumps(entities, indent=2)}

Return:
[
    {{
        "finding": "...",
        "value": "...",
        "severity": "normal|attention|urgent",
        "explanation": "Brief clinical note",
        "suggested_question": "Question for the doctor"
    }}
]"""

    result = await _call_asi1(system_prompt, user_prompt, temperature=0.2)

    try:
        cleaned = result.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1]
            cleaned = cleaned.rsplit("```", 1)[0]
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return [{"finding": "Unable to assess", "severity": "attention", "explanation": result}]


async def generate_explanation(findings: list, language: str = "english") -> str:
    """
    Generate patient-friendly explanation of medical findings using ASI-1.
    """
    system_prompt = f"""You are a compassionate medical communicator. Your job is to explain
    medical findings to patients in simple, clear language that a 6th grader could understand.

    Rules:
    - Never diagnose or prescribe
    - Use simple analogies to explain medical concepts
    - Use visual indicators: ✅ for normal, ⚠️ for attention needed, 🔴 for urgent
    - Be reassuring but honest
    - Always remind the patient to discuss with their doctor
    - Write in {language}
    - End with a "Questions to ask your doctor" section"""

    user_prompt = f"""Explain these medical findings to a patient in simple language:

{json.dumps(findings, indent=2)}

Write a warm, clear explanation that helps the patient understand their report."""

    return await _call_asi1(system_prompt, user_prompt, temperature=0.5)


async def translate_explanation(explanation: str, target_language: str) -> str:
    """
    Translate explanation to target Indian language using ASI-1.
    Uses cultural adaptation, not just literal translation.
    """
    system_prompt = f"""You are a medical translator specializing in Indian languages.
    Translate the given medical explanation to {target_language}.

    Rules:
    - Adapt medical concepts culturally, don't just translate literally
    - Keep medical terms in English parenthetically where helpful
    - Maintain the warm, compassionate tone
    - Keep visual indicators (✅, ⚠️, 🔴) as-is
    - Ensure the translation is natural and easy to read"""

    user_prompt = f"Translate this medical explanation to {target_language}:\n\n{explanation}"

    return await _call_asi1(system_prompt, user_prompt, temperature=0.3)
