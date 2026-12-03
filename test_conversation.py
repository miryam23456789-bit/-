from dotenv import load_dotenv
from openai import OpenAI, APIError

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
Help the user define furniture requirements
through a conversation.

Supported furniture types:
- sofa
- rug

Rules:
- Understand requests written in Hebrew.
- Remember information from previous messages.
- Update requirements when the user changes them.
- Keep previous requirements unless changed.
- Do not invent missing information.
- Ask a question if the furniture type is missing.
- Ask a question if the budget is missing.
- The budget must be positive and in Israeli shekels.
- If a furniture type is unsupported, say so.
- Do not recommend or invent products.

When all required information is available, return:

item_type: <furniture type>
max_budget: <budget>

Respond briefly in English.
"""

messages = [
    {
        "role": "system",
        "content": SYSTEM_PROMPT
    }
]

for turn in range(10):

    user_input = input("\nYou: ").strip()

    if user_input.lower() == "exit":
        break

    if not user_input:
        continue

    messages.append({
        "role": "user",
        "content": user_input
    })

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages
        )
    except APIError as error:
        messages.pop()
        print("API error:", type(error).__name__)
        continue

    reply = response.choices[0].message.content

    if not reply:
        messages.pop()
        print("No response received.")
        continue

    messages.append({
        "role": "assistant",
        "content": reply
    })

    print("HomeMind AI:", reply)

    if response.usage is not None:
        print("Input tokens:", response.usage.prompt_tokens)
        print("Output tokens:", response.usage.completion_tokens)

print("Conversation ended.")