from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(override=True)

MODEL = "gemini-3.5-flash-lite"

client = OpenAI(
    timeout=30.0,
    max_retries=0
)

response = client.chat.completions.create(
    model=MODEL,
    messages=[
        {
            "role": "user",
            "content": "In one sentence, what is an LLM?"
        }
    ]
)

print(response.choices[0].message.content)