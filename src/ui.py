"""ממשק משתמש מבוסס דפדפן לחיפוש פריט יחיד."""

import gradio as gr

if __package__:
    from . import catalog, chat, matcher
else:
    import catalog
    import chat
    import matcher


def _search(item_type: str, max_budget: float | None) -> str:
    """מחפש פריט מתאים באמצעות מודולי הליבה הקיימים."""
    budget_text = "" if max_budget is None else str(max_budget)
    try:
        search_request = chat.parse_search_request(f"{item_type}|{budget_text}")
    except ValueError as error:
        return str(error)

    products = catalog.search_by_item_type(search_request.item_type)
    match = matcher.find_one_within_budget(
        products,
        search_request.max_budget,
    )
    return chat.format_match_result(match)


def launch() -> None:
    """יוצר את מסך החיפוש ומפעיל אותו בדפדפן."""
    with gr.Blocks(title="HomeMind AI - MVP") as app:
        gr.Markdown("# HomeMind AI - MVP")
        item_type = gr.Textbox(
            label="סוג הרהיט",
            placeholder="למשל: ספה או sofa",
        )
        max_budget = gr.Number(
            label="תקציב מקסימלי (ש״ח)",
            precision=2,
        )
        search_button = gr.Button("חיפוש")
        result = gr.Textbox(label="תוצאה", interactive=False)

        search_button.click(
            fn=_search,
            inputs=[item_type, max_budget],
            outputs=result,
        )

    app.launch(inbrowser=True)
