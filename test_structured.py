from dotenv import load_dotenv
from openai import OpenAI, APIError, APIStatusError
from pydantic import BaseModel, ValidationError
from typing import Literal
import math

load_dotenv(override=True)

MODEL = "gemini-3.5-flash-lite"

client = OpenAI(
    timeout=30.0,
    max_retries=0
)


class FurnitureRequest(BaseModel):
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
Extract furniture type and maximum budget
from the user's request.

Rules:
- Understand requests written in Hebrew.
- Supported furniture types: sofa, rug.
- If furniture type is missing, use missing.
- If furniture type is unsupported,
  use unsupported.
- Extract the budget in Israeli shekels.
- If the budget is missing or invalid,
  return null.
- Do not invent information.
- Do not recommend products.
"""

user_text = input("Enter furniture request: ")

try:
    response = client.chat.completions.parse(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": user_text
            }
        ],
        response_format=FurnitureRequest
    )

    result = response.choices[0].message.parsed

    if result is None:
        print("No structured response received.")

    elif result.max_budget is not None and (
        not math.isfinite(result.max_budget)
        or result.max_budget <= 0
    ):
        print("Invalid budget.")

    else:
        print("\n--- STRUCTURED OUTPUT ---")
        print(result.model_dump_json(indent=2))

        print("\n--- PYTHON DATA ---")
        print("Furniture type:", result.item_type)
        print("Maximum budget:", result.max_budget)

        print("\n--- DATA TYPES ---")
        print(type(result.item_type))
        print(type(result.max_budget))

except APIStatusError as error:
    print("Status:", error.status_code)
    print("Details:", error.response.text)

except (APIError, ValidationError) as error:
    print("Error:", type(error).__name__)
    print(str(error))