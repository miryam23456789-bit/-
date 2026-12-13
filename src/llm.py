from dotenv import load_dotenv
from openai import OpenAI, APIError
from pydantic import BaseModel, ValidationError
from typing import Literal
import math

MODEL = "gemini-3.5-flash-lite"


class FurnitureRequest(BaseModel):
    intent: Literal["furniture_request", "unrelated"]

    item_type: Literal[
        "sofa",
        "rug",
        "missing",
        "unsupported"
    ]

    max_budget: float | None


SYSTEM_PROMPT = """
You are the request analysis component
of HomeMind AI.

Task:
Extract the current furniture requirements
from the entire conversation.

Rules:
- Understand requests written in Hebrew.
- Supported furniture types: sofa, rug.
- Remember previous requirements.
- Update requirements when the user changes them.
- Keep the previous budget even if the furniture
  type changes, unless the user changes the budget.
- If furniture type is missing, use missing.
- If furniture type is unsupported, use unsupported.
- Extract the maximum budget in Israeli shekels.
- A standalone number can specify the budget.
- If budget is missing or invalid, return null.
- Do not invent information.
- Do not recommend products.
- Classify the intent of the latest user message.
- Use furniture_request for furniture requests,
  budget updates and answers to clarification questions.
- Use unrelated for messages unrelated to furniture search.
- An unsupported furniture type is still a furniture_request.
- Unrelated messages must not change previous requirements.
"""


class FurnitureAnalysisError(Exception):
    pass


class FurnitureAnalyzer:

    def __init__(self):
        load_dotenv(override=True)

        self._client = OpenAI(
            timeout=30.0,
            max_retries=0
        )

        self._messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            }
        ]

        self.last_total_tokens = None

    def analyze(self, user_text: str) -> FurnitureRequest:

        self.last_total_tokens = None

        messages = self._messages + [
            {
                "role": "user",
                "content": user_text
            }
        ]

        try:
            response = self._client.chat.completions.parse(
                model=MODEL,
                messages=messages,
                response_format=FurnitureRequest
            )

            result = response.choices[0].message.parsed

        except (APIError, ValidationError) as error:
            raise FurnitureAnalysisError(
                "Furniture analysis failed."
            ) from error

        if result is None:
            raise FurnitureAnalysisError(
                "No valid response."
            )

        if result.intent == "unrelated":
            return result

        if result.max_budget is not None and (
            not math.isfinite(result.max_budget)
            or result.max_budget <= 0
        ):
            result.max_budget = None

        messages.append({
            "role": "assistant",
            "content": result.model_dump_json()
        })

        self._messages = messages

        if response.usage is not None:
            self.last_total_tokens = response.usage.total_tokens

        return result