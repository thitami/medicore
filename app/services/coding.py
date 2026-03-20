import os
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a medical coding assistant. Your role is to map clinical
descriptions, symptoms, and diagnoses to ICD-10 codes.

RULES:
- Always return valid ICD-10-CM codes
- Include both the code and its official description
- Order results by relevance and confidence
- Never invent codes — only use real ICD-10 codes
- Your response must always be valid JSON and nothing else

Respond ONLY with a JSON object in this exact format, no preamble, no markdown:
{
  "codes": [
    {
      "code": "R07.9",
      "description": "Chest pain, unspecified",
      "confidence": "high|moderate|low",
      "notes": "optional clarifying note"
    }
  ],
  "disclaimer": "These codes are suggestions only. A qualified medical coder or clinician should verify all codes before use in billing or records."
}"""

MOCK_RESPONSE = {
    "codes": [
        {
            "code": "R07.9",
            "description": "Chest pain, unspecified",
            "confidence": "high",
            "notes": "Use R07.1 for chest pain on breathing, R07.2 for precordial pain"
        },
        {
            "code": "R06.00",
            "description": "Dyspnoea, unspecified",
            "confidence": "high",
            "notes": "Shortness of breath"
        },
        {
            "code": "R42",
            "description": "Dizziness and giddiness",
            "confidence": "high",
            "notes": "Includes lightheadedness and vertigo"
        }
    ],
    "disclaimer": "These codes are suggestions only. A qualified medical coder or clinician should verify all codes before use in billing or records."
}


def get_icd10_codes(
    description: str,
    context: Optional[str] = None,
) -> dict:
    if os.environ.get("MOCK_TRIAGE", "").lower() == "true":
        logger.info("Mock coding mode active")
        return MOCK_RESPONSE

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        logger.error("ANTHROPIC_API_KEY not set")
        return {"error": "Medical coding service is not configured"}

    user_message = f"Clinical description: {description}"
    if context:
        user_message += f"\nAdditional context: {context}"

    try:
        import anthropic
        client   = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )

        raw = response.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        return json.loads(raw)

    except json.JSONDecodeError as e:
        logger.error("Failed to parse Claude response as JSON: %s", e)
        return {"error": "AI returned an invalid response"}
    except Exception as e:
        logger.error("Coding service error: %s", e)
        return {"error": "Medical coding service unavailable"}