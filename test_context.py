from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(override=True)

MODEL = "gemini-3.5-flash-lite"

client = OpenAI(
    timeout=30.0,
    max_retries=0
)

SYSTEM_PROMPT = """
You are the request analysis component
of HomeMind AI.

Task:
Extract the furniture type and maximum budget
from the user's request.

Supported furniture types:
- sofa
- rug

Rules:
- Understand requests written in Hebrew.
- Do not invent missing information.
- If the furniture type is missing, return missing.
- If the furniture type is unsupported,
  return unsupported.
- If the budget is missing, return missing.
- Return the budget as a number in Israeli shekels.
- Do not recommend products.

Output:
item_type: <furniture type>
max_budget: <budget>
"""

user_text = input("Enter furniture request: ")

response = client.chat.completions.create(
    model=MODEL,
    messages=[
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },
        {
            "role": "user",
            "content": "אני רוצה ספה עד אלף שקל"
        },
        {
            "role": "assistant",
            "content": "item_type: sofa\nmax_budget: 1000"
        },
        {
            "role": "user",
            "content": "אני מחפשת שטיח"
        },
        {
            "role": "assistant",
            "content": "item_type: rug\nmax_budget: missing"
        },
        {
            "role": "user",
            "content": user_text
        }
    ]
)

print(response.choices[0].message.content)
print("\n--- TOKEN USAGE ---")

usage = response.usage

if usage is not None:
    print("Input tokens:", usage.prompt_tokens)
    print("Output tokens:", usage.completion_tokens)
    print("Total tokens:", usage.total_tokens)

    details = usage.prompt_tokens_details

    if details is not None:
        print("Cached tokens:", details.cached_tokens)
    else:
        print("Cached tokens: Not reported")
else:
    print("Token usage: Not reported")