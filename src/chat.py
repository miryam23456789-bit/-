"""מודול חיבור ל-Gemini לחילוץ בקשת חיפוש רהיט ותקציב."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import json
import os

from dotenv import load_dotenv
from openai import OpenAI

if __package__:
    from .matcher import MatchResult
else:
    from matcher import MatchResult

load_dotenv(override=True)

MODEL = "gemini-2.5-flash"

INSTRUCTIONS = """
אתה עוזר בחנות רהיטים. קרא את בקשת הלקוח והחזר רק JSON במבנה הבא:
{"item_type": "sofa", "max_budget": 1000}

כללים:
- item_type יכול להיות רק: "sofa" (עבור ספה), "rug" (עבור שטיח), או "unknown" (לכל דבר אחר).
- max_budget הוא מספר התקציב. אם הלקוח לא כתב תקציב, החזר -1.
""".strip()


@dataclass(frozen=True)
class SearchRequest:
    """בקשת חיפוש מובנית."""

    item_type: str
    max_budget: Decimal


def parse_search_request(user_text: str) -> SearchRequest:
    """מפענח טקסט חופשי של משתמש לסוג רהיט ותקציב."""
    text = user_text.strip()
    if not text:
        raise ValueError("יש להזין בקשה לחיפוש.")

    client = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        base_url=os.getenv(
            "OPENAI_BASE_URL",
            "https://generativelanguage.googleapis.com/v1beta/openai/",
        ).strip(),
    )

    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        messages=[
            {"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": text},
        ],
        response_format={"type": "json_object"},
    )

    data = json.loads(response.choices[0].message.content or "{}")
    item_type = data.get("item_type", "unknown")
    raw_budget = data.get("max_budget", -1)

    if item_type not in ("sofa", "rug"):
        raise ValueError("אנו מוכרים כרגע רק ספות (sofa) ושטיחים (rug).")

    try:
        budget = Decimal(str(raw_budget))
    except InvalidOperation as error:
        raise ValueError("התקציב חייב להיות מספר.") from error

    if budget <= 0:
        raise ValueError("אנא ציינו תקציב חיובי (למשל: ספה עד 1000 שקל).")

    return SearchRequest(item_type=item_type, max_budget=budget)


def format_match_result(match: MatchResult) -> str:
    """מציג את תוצאת ההתאמה למשתמש."""
    if match.product is None:
        return "No matching item found within budget"
    return f"{match.product.name} - {match.product.price}"