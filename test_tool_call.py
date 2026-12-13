from dotenv import load_dotenv
from openai import OpenAI, APIError
import json
from src.tools import search_furniture

load_dotenv(override=True)

MODEL = "gemini-3.5-flash-lite"

client = OpenAI(
    timeout=30.0,
    max_retries=0
)

tools = [
    {
        "type": "function",
        "function": {
            "name": "search_furniture",
            "description": (
                "Search the furniture catalog "
                "by furniture type and maximum budget in ILS."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "item_type": {
                        "type": "string",
                        "enum": ["sofa", "rug"]
                    },
                    "max_budget": {
                        "type": "number",
                        "description": "Maximum positive budget in ILS"
                    }
                },
                "required": ["item_type", "max_budget"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "ask_for_details",
            "description": (
                "Request missing or invalid furniture "
                "search information."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "missing_field": {
                        "type": "string",
                        "enum": ["item_type", "max_budget"]
                    }
                },
                "required": ["missing_field"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "other_request",
            "description": (
                "Handle unrelated requests or "
                "unsupported furniture types."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "enum": ["unrelated", "unsupported"]
                    }
                },
                "required": ["reason"]
            }
        }
    }
]

SYSTEM_PROMPT = """
You are HomeMind AI.

Understand furniture requests in Hebrew.

Choose exactly one appropriate tool.

Use search_furniture for supported furniture
requests with a valid positive budget.

Use ask_for_details when required information
is missing or invalid.

Use other_request for unrelated requests
or unsupported furniture types.

Supported furniture types: sofa, rug.

Do not invent budgets or products.

When given a tool result, answer based on it.
Clearly distinguish the product price
from the user's maximum budget.
A budget of zero or a negative budget is invalid.

Never call search_furniture with a zero
or negative budget.

For example:
User: אני רוצה ספה עד מינוס 100 שקל
Correct tool: ask_for_details
missing_field: max_budget
Answer in English.
"""

user_text = input("You: ")

messages = [
    {
        "role": "system",
        "content": SYSTEM_PROMPT
    },
    {
        "role": "user",
        "content": user_text
    }
]

try:
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=tools,
        tool_choice="required"
    )

    message = response.choices[0].message

    if len(message.tool_calls or []) != 1:
        print("Error: Expected exactly one tool call.")
        raise SystemExit(1)

    messages.append(message)

    for tool_call in message.tool_calls:

        print("\n--- TOOL CALL ---")
        print("Tool name:", tool_call.function.name)

        try:
            arguments = json.loads(
                tool_call.function.arguments
            )

            print("Arguments:")
            print(json.dumps(arguments, indent=4))

            if not isinstance(arguments, dict):
                raise ValueError("Invalid arguments")

            if tool_call.function.name == "search_furniture":

                result = search_furniture(**arguments)

            elif tool_call.function.name == "ask_for_details":

                questions = {
                    "item_type": (
                        "What furniture are you looking for?"
                    ),
                    "max_budget": (
                        "What is your maximum positive budget?"
                    )
                }

                result = {
                    "message": questions.get(
                        arguments.get("missing_field"),
                        "Please clarify your request."
                    )
                }

            elif tool_call.function.name == "other_request":

                responses = {
                    "unrelated": (
                        "I can help with furniture search."
                    ),
                    "unsupported": (
                        "This furniture type is not supported."
                    )
                }

                result = {
                    "message": responses.get(
                        arguments.get("reason"),
                        "Please clarify your request."
                    )
                }

            else:
                result = {"error": "Unknown tool"}

        except (ValueError, TypeError) as error:
            result = {
                "error": "Invalid tool arguments",
                "message": str(error)
            }

        print("\n--- TOOL RESULT ---")
        print(result)

        messages.append({
            "role": "tool",
            "tool_call_id": tool_call.id,
            "content": json.dumps(result)
        })

    print("\n--- FINAL RESPONSE ---")

    if result.get("error"):
        print(
            "HomeMind AI:",
            result["message"]
        )

    else:
        final_response = client.chat.completions.create(
            model=MODEL,
            messages=messages
        )

        answer = final_response.choices[0].message.content

        print(
            "HomeMind AI:",
            answer or result.get(
                "message",
                "Please try again."
            )
        )
except APIError as error:
    print("Error:", type(error).__name__)
    print("Details:", str(error))