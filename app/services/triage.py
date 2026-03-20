import os
import json
import logging
from typing import Optional

import anthropic

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a medical triage assistant API. Your role is to assess symptoms
and provide structured guidance to help patients understand the urgency of their situation.

IMPORTANT RULES:
- Never diagnose definitively — always recommend consulting a healthcare professional
- Always err on the side of caution for urgency assessment
- Flag any red flag symptoms immediately as high urgency
- Your response must always be valid JSON and nothing else

RED FLAGS that always require "high" urgency:
- Chest pain or pressure
- Difficulty breathing
- Signs of stroke (facial drooping, arm weakness, speech difficulty)
- Severe bleeding
- Loss of consciousness
- Severe allergic reaction
- Suicidal thoughts

Respond ONLY with a JSON object in this exact format, no preamble, no markdown:
{
  "urgency": "low|moderate|high|emergency",
  "urgency_explanation": "brief explanation of urgency level",
  "possible_conditions": ["condition1", "condition2"],
  "red_flags_detected": ["flag1"] or [],
  "recommended_specialties": ["specialty1", "specialty2"],
  "recommendation": "plain English advice for the patient",
  "disclaimer": "This is not a medical diagnosis. Please consult a healthcare professional."
}"""


def assess_symptoms(
    symptoms: list,
    patient_age: Optional[int] = None,
    patient_sex: Optional[str] = None,
) -> dict:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        logger.error("ANTHROPIC_API_KEY not set")
        return {"error": "AI triage service is not configured"}

    patient_context = ""
    if patient_age:
        patient_context += f"Patient age: {patient_age}. "
    if patient_sex:
        patient_context += f"Patient sex: {patient_sex}. "

    user_message = f"""
{patient_context}
Symptoms reported: {', '.join(symptoms)}

Please assess these symptoms and respond with the JSON format specified.
"""

    try:
        client   = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )

        raw = response.content[0].text.strip()

        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        result = json.loads(raw)
        return result

    except json.JSONDecodeError as e:
        logger.error("Failed to parse Claude response as JSON: %s", e)
        return {"error": "AI returned an invalid response"}
    except Exception as e:
        logger.error("Triage service error: %s", e)
        return {"error": "AI triage service unavailable"}