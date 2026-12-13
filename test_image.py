from dotenv import load_dotenv
from openai import OpenAI, APIError
from pathlib import Path
import base64
from bidi.algorithm import get_display

load_dotenv(override=True)

MODEL = "gemini-3.5-flash-lite"

client = OpenAI(
    timeout=60.0,
    max_retries=0
)

image_path = Path(__file__).resolve().parent / "room.jpg"

if not image_path.is_file():
    print("Image not found: room.jpg")
    raise SystemExit(1)

image_data = base64.b64encode(
    image_path.read_bytes()
).decode("utf-8")

image_url = f"data:image/jpeg;base64,{image_data}"

try:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": """
Analyze this room.

Identify:
1. Room type.
2. Visible furniture.
3. Main colors.
4. Interior design style.
5. Suggestions for improvement.

Do not invent exact measurements.
Mention uncertainty when necessary.
Answer in both Hebrew and English.
First provide the full analysis in Hebrew.
Then provide the same analysis in English.
Use separate sections for each language.
Avoid Markdown formatting.
Do not mix Hebrew and English in the same line.
"""
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": image_url
                        }
                    }
                ]
            }
        ]
    )

    print("--- ROOM ANALYSIS ---")
    answer = response.choices[0].message.content

    for line in answer.splitlines():
        if any("\u0590" <= char <= "\u05FF" for char in line):
         print(get_display(line, base_dir="R"))
        else:
            print(line)

    if response.usage is not None:
        print("Total tokens:", response.usage.total_tokens)

except APIError as error:
    print("Error:", type(error).__name__)
    print("Status:", getattr(error, "status_code", None))