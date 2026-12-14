
"""ממשק המשתמש של HomeMind AI."""

import gradio as gr
import inspect
from openai import OpenAIError

from src import catalog, chat, matcher
from src.llm import design_reply


def _search(item_type, max_budget):

    budget_text = "" if max_budget is None else str(max_budget)

    try:
        request = chat.parse_search_request(
            f"{item_type}|{budget_text}"
        )
    except ValueError as error:
        return str(error)

    products = catalog.search_by_item_type(
        request.item_type
    )

    match = matcher.find_one_within_budget(
        products,
        request.max_budget
    )

    return chat.format_match_result(match)


def _chat_turn(user_text, state):

    display = state["display"]
    history = state["history"]

    if not user_text or not user_text.strip():
        return "", display, state

    try:

        answer, history = design_reply(
            user_text,
            history
        )

    except OpenAIError as error:

        print(
            "AI error:",
            type(error).__name__,
            getattr(error, "status_code", None)
        )

        answer = (
            "אירעה שגיאה בחיבור לבינה המלאכותית. "
            "נסי לשלוח שוב את ההודעה."
        )

    display = display + [
        {
            "role": "user",
            "content": user_text
        },
        {
            "role": "assistant",
            "content": answer
        }
    ]

    new_state = {
        "display": display,
        "history": history
    }

    return "", display, new_state


def _reset_chat():

    return "", [], {
        "display": [],
        "history": []
    }


def launch():

    with gr.Blocks(title="HomeMind AI") as app:

        gr.Markdown("# HomeMind AI")
        gr.Markdown("### העוזר האישי שלך לעיצוב הבית")

        with gr.Tab("עוזר עיצוב חכם"):

            state = gr.State({
                "display": [],
                "history": []
            })

            chatbot_options = (
                {"type": "messages"}
                if "type" in inspect.signature(
                    gr.Chatbot
                ).parameters
                else {}
            )

            chatbot = gr.Chatbot(
                label="HomeMind AI",
                height=500,
                **chatbot_options
            )

            user_text = gr.Textbox(
                label="בואי נדבר על הבית שלך",
                placeholder=(
                    "ספרי לי על החדר שלך, "
                    "הסגנון שאת אוהבת ומה תרצי לשנות..."
                ),
                lines=2
            )

            with gr.Row():

                send_button = gr.Button(
                    "שליחה",
                    variant="primary"
                )

                reset_button = gr.Button(
                    "שיחה חדשה"
                )

            gr.on(
                triggers=[
                    send_button.click,
                    user_text.submit
                ],
                fn=_chat_turn,
                inputs=[user_text, state],
                outputs=[user_text, chatbot, state]
            )

            reset_button.click(
                fn=_reset_chat,
                outputs=[user_text, chatbot, state]
            )

            chatbot.clear(
                fn=_reset_chat,
                outputs=[user_text, chatbot, state]
            )

        with gr.Tab("חיפוש רגיל"):

            item_type = gr.Textbox(
                label="סוג הרהיט",
                placeholder="למשל: ספה"
            )

            max_budget = gr.Number(
                label="תקציב מקסימלי בש״ח",
                precision=2
            )

            search_button = gr.Button("חיפוש")

            result = gr.Textbox(
                label="תוצאה",
                interactive=False
            )

            search_button.click(
                fn=_search,
                inputs=[item_type, max_budget],
                outputs=result
            )

    app.launch(inbrowser=True)
