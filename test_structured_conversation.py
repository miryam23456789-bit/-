from dotenv import load_dotenv
from openai import OpenAI, APIError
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
"""

messages = [
    {
        "role": "system",
        "content": SYSTEM_PROMPT
    }
]

for turn in range(10):

    user_text = input("\nYou: ").strip()

    if user_text.lower() == "exit":
        break

    if not user_text:
        continue

    messages.append({
        "role": "user",
        "content": user_text
    })

    try:
        response = client.chat.completions.parse(
            model=MODEL,
            messages=messages,
            response_format=FurnitureRequest
        )

        result = response.choices[0].message.parsed

    except (APIError, ValidationError) as error:
        messages.pop()
        print("Error:", type(error).__name__)
        continue

    if result is None:
        messages.pop()
        print("No valid response.")
        continue

    if result.max_budget is not None and (
        not math.isfinite(result.max_budget)
        or result.max_budget <= 0
    ):
        result.max_budget = None

    messages.append({
        "role": "assistant",
        "content": result.model_dump_json()
    })

    if result.item_type == "unsupported":
        print("HomeMind AI: This furniture type is not supported.")

    elif result.item_type == "missing":
        print("HomeMind AI: What furniture are you looking for?")

    elif result.max_budget is None:
        print("HomeMind AI: What is your maximum budget?")

    else:
        print("HomeMind AI: Ready to search!")
        print("Furniture:", result.item_type)
        print("Budget:", result.max_budget)

    if response.usage is not None:
        print("Total tokens:", response.usage.total_tokens)

print("Conversation ended.")