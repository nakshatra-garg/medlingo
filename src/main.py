"""
MedLingo AI - Medical Report Simplifier
Main FastAPI application entry point.
Built for Ideathon 2026 | Powered by ASI-1
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import os

from .report_parser import parse_report
from .asi1_engine import (
    extract_medical_entities,
    assess_clinical_significance,
    generate_explanation,
    translate_explanation,
)

app = FastAPI(
    title="MedLingo AI",
    description="Transform complex medical reports into simple, patient-friendly explanations",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SimplifyRequest(BaseModel):
    report_text: str
    language: str = "english"
    patient_age: Optional[int] = None
    patient_gender: Optional[str] = None


class SimplifyResponse(BaseModel):
    original_text: str
    entities: dict
    findings: list
    simplified_explanation: str
    severity_summary: dict
    doctor_questions: list
    language: str


@app.get("/")
async def root():
    return {
        "message": "Welcome to MedLingo AI",
        "description": "Upload a medical report to get a patient-friendly explanation",
        "version": "0.1.0",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post("/api/v1/simplify/text", response_model=SimplifyResponse)
async def simplify_text(request: SimplifyRequest):
    """Simplify medical report from raw text input."""
    try:
        # Step 1: Extract medical entities using ASI-1
        entities = await extract_medical_entities(request.report_text)

        # Step 2: Assess clinical significance
        findings = await assess_clinical_significance(
            entities,
            patient_age=request.patient_age,
            patient_gender=request.patient_gender,
        )

        # Step 3: Generate patient-friendly explanation
        explanation = await generate_explanation(findings, language="english")

        # Step 4: Translate if needed
        if request.language != "english":
            explanation = await translate_explanation(explanation, request.language)

        # Step 5: Generate doctor questions
        doctor_questions = [
            f.get("suggested_question", "")
            for f in findings
            if f.get("suggested_question")
        ]

        severity_summary = {
            "normal": sum(1 for f in findings if f.get("severity") == "normal"),
            "attention": sum(1 for f in findings if f.get("severity") == "attention"),
            "urgent": sum(1 for f in findings if f.get("severity") == "urgent"),
        }

        return SimplifyResponse(
            original_text=request.report_text,
            entities=entities,
            findings=findings,
            simplified_explanation=explanation,
            severity_summary=severity_summary,
            doctor_questions=doctor_questions,
            language=request.language,
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/simplify/upload")
async def simplify_upload(
    file: UploadFile = File(...),
    language: str = "english",
):
    """Simplify medical report from PDF/image upload."""
    try:
        # Step 0: Parse the uploaded file (OCR + PDF extraction)
        content = await file.read()
        report_text = await parse_report(content, file.filename)

        # Reuse the text simplification pipeline
        request = SimplifyRequest(report_text=report_text, language=language)
        return await simplify_text(request)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/languages")
async def supported_languages():
    """Return list of supported languages."""
    return {
        "languages": [
            {"code": "english", "name": "English"},
            {"code": "hindi", "name": "Hindi (हिन्दी)"},
            {"code": "tamil", "name": "Tamil (தமிழ்)"},
            {"code": "telugu", "name": "Telugu (తెలుగు)"},
            {"code": "bengali", "name": "Bengali (বাংলা)"},
            {"code": "marathi", "name": "Marathi (मराठी)"},
            {"code": "kannada", "name": "Kannada (ಕನ್ನಡ)"},
            {"code": "gujarati", "name": "Gujarati (ગુજરાતી)"},
        ]
    }
