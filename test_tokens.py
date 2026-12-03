import os
from dotenv import load_dotenv
from openai import OpenAI, APIStatusError

load_dotenv(override=True)

MODEL = "gemini-3.5-flash-lite"

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY", "").strip(),
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    timeout=30.0,
    max_retries=0
)

try:
    stream = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": "In five words, describe a modern living room."
            }
        ],
        stream=True
    )

    for chunk in stream:
        if chunk.choices:
            text = chunk.choices[0].delta.content

            if text:
                print(text, end="", flush=True)

    print("\nSUCCESS!")

except APIStatusError as error:
    print("Status:", error.status_code)
    print("Details:", error.response.text)