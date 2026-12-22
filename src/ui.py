"""ממשק המשתמש של HomeMind AI."""

import gradio as gr
import inspect
import tempfile
from pathlib import Path
from openai import OpenAIError
from src import catalog, chat, matcher
from src.llm import design_reply, design_reply_with_image
from src.visualizer import prepare_room_image, generate_room_design, VisualizationError

# עיצוב הממשק בלבד: צבעים, טיפוגרפיה ובועות השיחה.
CSS = """
:root { --hm-ink:#293c34; --hm-muted:#6f786b; --hm-line:#e4dfd4; }
html, body, gradio-app { background:#f4f1e9 !important; }
gradio-app { width:100% !important; max-width:none !important; }
.gradio-container {
    width:100% !important; max-width:100% !important; min-width:0 !important;
    box-sizing:border-box !important; margin:0 !important;
    padding:clamp(12px,2vw,30px) !important;
    background:#f4f1e9 !important; font-family:Arial,sans-serif !important;
    color:var(--hm-ink) !important;
    --body-text-color:#293c34; --body-text-color-subdued:#657267;
    --block-background-fill:#fffdf8; --block-border-color:#e4dfd4;
    --input-background-fill:#fffdf8; --input-border-color:#e4dfd4;
    --background-fill-primary:#f4f1e9; --background-fill-secondary:#faf8f2;
    --color-accent:#63785d; --color-accent-soft:#e5eade;
}
#hm-shell { width:100% !important; max-width:1680px !important; margin:0 auto !important; gap:14px !important; }
#home-header { display:flex; align-items:center; justify-content:space-between; gap:18px;
    background:linear-gradient(110deg,#2e4439,#50654d); color:#fff; border-radius:18px;
    padding:18px 28px; min-height:98px; box-sizing:border-box; }
#home-header .brand { font-family:Georgia,serif; font-size:clamp(28px,3vw,43px); line-height:1.05;
    font-weight:500; margin:4px 0; color:#fff; letter-spacing:-1.2px; }
#home-header .eyebrow { font-size:10px; letter-spacing:3px; color:#ddcfab; }
#home-header .tagline { color:#f1eadb; margin:0; font-size:clamp(14px,1.2vw,18px); line-height:1.6; }
#home-header .hero-copy { text-align:right; direction:rtl; }
#home-header .hero-copy strong { font-family:Arial,sans-serif; font-size:clamp(17px,1.7vw,24px); color:#fff; }
#home-header .hero-copy span { display:block; color:#e7e4d6; font-size:13px; margin-top:5px; }
#hm-tabs { border:0 !important; background:transparent !important; }
#hm-tabs [role="tablist"] { gap:7px; border-bottom:1px solid var(--hm-line) !important; }
#hm-tabs [role="tab"] { color:#53654e !important; padding:10px 18px !important; font-weight:600; border-radius:9px 9px 0 0; }
#hm-tabs [role="tab"][aria-selected="true"] { background:#e3e8da !important; color:#304a39 !important; border-color:#6b805e !important; }
#workspace { gap:18px !important; align-items:stretch !important; direction:ltr !important; }
#chat-panel, #studio-panel { min-width:0; background:#fffdf8 !important; border:1px solid var(--hm-line) !important;
    border-radius:18px !important; padding:14px !important; box-sizing:border-box; gap:10px !important;
    box-shadow:0 3px 15px #3e453708; }
#chat-panel { flex:3 1 0 !important; }
#studio-panel { flex:1 1 0 !important; min-width:270px !important; }
.hm-section { display:flex; justify-content:space-between; align-items:center; gap:10px; direction:rtl; text-align:right; }
.hm-section h2 { margin:0; font-size:19px; color:#293c34; font-weight:700; }
.hm-section p { margin:4px 0 0; color:#727c6d; font-size:12px; }
.hm-status { color:#53674d; background:#e8ede1; padding:5px 10px; border-radius:20px; font-size:11px; white-space:nowrap; }
#design-chat { border:1px solid #e9e4d9 !important; border-radius:14px !important; background:#fbfaf6 !important; overflow:hidden;
    --body-text-color:#293c34; --color-text-link:#41634e; }
#design-chat .bubble-wrap { background:#fbfaf6 !important; }
#design-chat .message-wrap, #design-chat .bubble-wrap, #design-chat .flex-wrap { direction:ltr !important; }
#design-chat .message-row { direction:ltr !important; padding:4px 8px !important; }
#design-chat .bubble { margin:8px 14px !important; }
/* המשתמשת משמאל, הסוכן מימין. כיוון הטקסט בתוך הבועה בעברית. */
#design-chat .message-row.user-row, #design-chat .bubble.user-row { align-self:flex-start !important; flex-direction:row !important; justify-content:flex-start !important; }
#design-chat .message-row.bot-row, #design-chat .bubble.bot-row { align-self:flex-end !important; flex-direction:row-reverse !important; justify-content:flex-start !important; }
#design-chat .message.user, #design-chat .message.bot { max-width:86% !important; border:0 !important;
    border-radius:16px !important; box-shadow:none !important; overflow-wrap:anywhere; color:#293c34 !important; }
#design-chat .message.user { align-self:flex-start !important; background:#e1eadb !important; border-bottom-left-radius:4px !important; }
#design-chat .message.bot { align-self:flex-end !important; background:#f0e8da !important; border-bottom-right-radius:4px !important; }
#design-chat .message, #design-chat .message .md, #design-chat .message .prose, #design-chat .message .markdown,
#design-chat .message .message-content { direction:rtl !important; text-align:right !important; color:#293c34 !important; line-height:1.7 !important; }
#design-chat .message pre, #design-chat .message code { direction:ltr; }
#design-chat .message ul, #design-chat .message ol { padding-inline-start:1.5em; padding-inline-end:0; }
#room-input, #room-upload, #regular-result { background:#fffdf8 !important; border:1px solid #e4dfd4 !important; border-radius:12px !important; }
#room-input textarea, #regular-type textarea, #regular-result textarea { direction:rtl !important; text-align:right !important; }
#room-input label, #room-upload label { direction:rtl !important; text-align:right !important; }
#privacy-note { direction:rtl; text-align:right; color:#727c6d; font-size:12px; }
#send-design, #regular-search { background:#526b4e !important; color:white !important; border:1px solid #526b4e !important; border-radius:10px !important; min-height:40px; }
#send-design:hover, #regular-search:hover { background:#3e5740 !important; }
#new-design { background:#f1ece2 !important; color:#30463b !important; border:1px solid #ded5c6 !important; border-radius:10px !important; min-height:40px; }
.hm-guide { direction:rtl; text-align:right; padding:13px; border-radius:12px; background:#f4f1e9; }
.hm-guide h3 { margin:0 0 9px; font-size:15px; color:#293c34; }
.hm-guide p { margin:7px 0; color:#53654e; font-size:13px; line-height:1.5; }
.hm-guide b { color:#293c34; }
.hm-swatches { display:flex; gap:7px; margin:12px 0 5px; }
.hm-swatches span { flex:1; height:26px; border-radius:6px; border:1px solid #0000000d; }
.hm-guide small { font-size:11px; color:#727c6d; }
#design-chat .message img { max-width:100% !important; max-height:520px !important; object-fit:contain; border-radius:12px; }
#demo-note { direction:rtl; text-align:right; color:#657267; font-size:12px; }
@media(max-width:850px) {
    #workspace { flex-direction:column !important; }
    #chat-panel, #studio-panel { width:100% !important; min-width:0 !important; }
    #home-header { padding:16px; }
    #home-header .hero-copy { display:none; }
}
"""

HEADER = """
<header id="home-header" dir="ltr">
    <div><div class="eyebrow">HOMEMIND / DESIGN STUDIO</div>
    <h1 class="brand">HomeMind AI</h1>
    <p class="tagline" dir="rtl" style="text-align:left">הבית שלך. הסגנון שלך. התקציב שלך.</p></div>
    <div class="hero-copy"><strong>הופכות רעיונות לבית אמיתי.</strong><span>עיצוב אישי · השראה · התאמה לתקציב</span></div>
</header>
"""

CHAT_HEADING = """
<div class="hm-section"><div><h2>הסטודיו האישי שלך</h2><p>דברי עם העוזר על עיצוב הבית שלך</p></div><span class="hm-status">עוזר עיצוב AI</span></div>
"""
SIDE_HEADING = """
<div class="hm-section"><div><h2>החדר שלך</h2><p>תמונה אחת היא התחלה מצוינת</p></div></div>
"""
GUIDE = """
<div class="hm-guide"><h3>איך מתחילים?</h3>
<p><b>01.</b> צרפי תמונה של החדר או תארי אותו.</p>
<p><b>02.</b> ספרי לנו על הסגנון שאת אוהבת ועל התקציב.</p>
<p><b>03.</b> קבלי הדמיה והמלצות בצ׳אט. בקשי שינוי נוסף באותה שיחה.</p>
<div class="hm-swatches" aria-hidden="true"><span style="background:#d4c3a7"></span><span style="background:#eae1ce"></span><span style="background:#96a28a"></span><span style="background:#52664e"></span><span style="background:#a67f5f"></span></div>
<small>השראה עיצובית · גוונים טבעיים וחמים</small></div>
"""

def _search(item_type, max_budget):
    budget_text = "" if max_budget is None else str(max_budget)
    try:
        request = chat.parse_search_request(f"{item_type}|{budget_text}")
    except ValueError as error:
        return str(error)
    products = catalog.search_by_item_type(request.item_type)
    match = matcher.find_one_within_budget(products, request.max_budget)
    return chat.format_match_result(match)


def _initial_state():
    return {"display": [], "history": [], "room_bytes": None,
            "latest_image": None, "generated_files": []}


def _cleanup_state(state):
    for path in (state or {}).get("generated_files", []):
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            pass


def _chat_turn(user_text, image_path, state):
    """A single send action: agent decides which tools and whether to visualize."""
    display = list(state["display"])
    history = state["history"]
    user_text = (user_text or "").strip()
    if not user_text and not image_path:
        return "", None, display, state
    if not user_text:
        user_text = "נתחי את החדר, הציעי כיוון עיצובי והציגי הדמיה."
    display_text = ("📷 צורפה תמונה\n\n" if image_path else "") + user_text
    room_bytes = state.get("room_bytes")
    latest_image = state.get("latest_image")
    generated_files = list(state.get("generated_files", []))
    generated_path = None
    image_error = None
    try:
        if image_path:
            room_bytes = prepare_room_image(image_path)
            # A newly uploaded room is not a revision of an older room.
            latest_image = None
    except (ValueError, OSError):
        gr.Warning("לא ניתן לעבד את התמונה. בחרי JPG, PNG או WEBP עד 5MB.")
        return user_text, image_path, display, state

    def render_tool(prompt, base, products=None):
        nonlocal generated_path, latest_image, image_error
        try:
            reference = (latest_image or room_bytes) if base == "latest" else room_bytes
            print("FLUX base:", base if latest_image else "original")
            image = generate_room_design(reference, prompt, products=products)
            # Save privately in the OS temporary directory, not in the repository.
            with tempfile.NamedTemporaryFile(prefix="homemind_", suffix=".png", delete=False) as output:
                path = output.name
            try:
                image.save(path, format="PNG")
            except (OSError, ValueError):
                Path(path).unlink(missing_ok=True)
                raise
            try:
                latest_image = prepare_room_image(path)
            except (OSError, ValueError):
                # Keep the displayed image, but fall back to the original for revisions.
                latest_image = None
            generated_path = path
            generated_files.append(path)
            return {"generated": True, "message": "The conceptual image is displayed in the chat. It is not a verified product photo or a precise floor plan."}
        except VisualizationError as error:
            image_error = str(error)
        except (OSError, ValueError):
            image_error = "לא ניתן היה לעבד את ההדמיה."
        return {"generated": False, "message": image_error}

    image_tool = render_tool if room_bytes else None
    try:
        if image_path:
            answer, history = design_reply_with_image(user_text, image_path, history, image_tool=image_tool)
        else:
            answer, history = design_reply(user_text, history, image_tool=image_tool)
    except OpenAIError as error:
        print("AI error:", type(error).__name__, getattr(error, "status_code", None))
        gr.Warning("אירעה שגיאה בחיבור לבינה המלאכותית. נסי שוב.")
        return user_text, image_path, display, state
    except (ValueError, OSError):
        gr.Warning("לא ניתן לעבד את התמונה או הבקשה.")
        return user_text, image_path, display, state
    if image_error and not generated_path:
        # A failed image request remains visible even if the language model is vague.
        if image_error not in answer:
            answer += "\n\n**ההדמיה לא נוצרה:** " + image_error
    display.append({"role": "user", "content": display_text})
    if generated_path:
        display.append({"role": "assistant", "content": {"path": generated_path, "alt_text": "הדמיית עיצוב החדר"}})
    display.append({"role": "assistant", "content": answer})
    new_state = {"display": display, "history": history, "room_bytes": room_bytes,
                 "latest_image": latest_image, "generated_files": generated_files}
    return "", None, display, new_state


def _reset_chat(state):
    _cleanup_state(state)
    return "", None, [], _initial_state()


def launch():
    with gr.Blocks(title="HomeMind AI", fill_width=True) as app:
        with gr.Column(elem_id="hm-shell"):
            gr.HTML(HEADER)
            with gr.Tabs(elem_id="hm-tabs"):
                with gr.Tab("עוזר עיצוב חכם"):
                    state = gr.State(_initial_state(), delete_callback=_cleanup_state)
                    chatbot_options = (
                        {"type": "messages"}
                        if "type" in inspect.signature(gr.Chatbot).parameters
                        else {}
                    )
                    with gr.Row(elem_id="workspace"):
                        with gr.Column(scale=3, min_width=300, elem_id="chat-panel"):
                            gr.HTML(CHAT_HEADING)
                            chatbot = gr.Chatbot(
                                label="HomeMind AI",
                                show_label=False,
                                height="clamp(300px, calc(100dvh - 365px), 680px)",
                                layout="bubble",
                                rtl=True,
                                elem_id="design-chat",
                                placeholder="<div dir='rtl' style='text-align:center;padding:24px;color:#53654e'><h2>בואי נעצב את הבית שלך</h2><p>צרפי תמונה, ספרי לי מה תרצי לשנות וקבלי הדמיה כאן בצ׳אט.</p></div>",
                                **chatbot_options,
                            )
                            user_text = gr.Textbox(
                                label="מה תרצי לשנות בבית?",
                                placeholder="למשל: אני רוצה סלון מודרני וחמים עד 3,000 שקל...",
                                lines=2,
                                elem_id="room-input",
                            )
                            with gr.Row():
                                send_button = gr.Button("שליחת הודעה", variant="primary", elem_id="send-design", scale=2)
                                reset_button = gr.Button("שיחה חדשה", elem_id="new-design")
                        with gr.Column(scale=1, min_width=270, elem_id="studio-panel"):
                            gr.HTML(SIDE_HEADING)
                            room_image = gr.Image(
                                label="צרפי תמונה של החדר",
                                type="filepath",
                                sources=["upload"],
                                height=200,
                                elem_id="room-upload",
                            )
                            gr.Markdown("שליחת תמונה מאפשרת ל-Gemini לנתח אותה ול-Cloudflare ליצור הדמיה אוטומטית בעת בקשת שינוי. אפשר לבקש ייעוץ ללא הדמיה.", elem_id="privacy-note")
                            gr.Markdown("ההדמיות להמחשה בלבד. מוצרים מהאינטרנט מוצגים עם מקור ומחיר מהחיפוש; הקטלוג המקומי הוא גיבוי להדגמה בלבד.", elem_id="demo-note")
                            gr.HTML(GUIDE)
                    gr.on(
                        triggers=[send_button.click, user_text.submit],
                        fn=_chat_turn,
                        inputs=[user_text, room_image, state],
                        outputs=[user_text, room_image, chatbot, state],
                        concurrency_id="design-session", concurrency_limit=1,
                    )
                    reset_button.click(fn=_reset_chat, inputs=[state], outputs=[user_text, room_image, chatbot, state], concurrency_id="design-session", concurrency_limit=1)
                    chatbot.clear(fn=_reset_chat, inputs=[state], outputs=[user_text, room_image, chatbot, state], concurrency_id="design-session", concurrency_limit=1)
                with gr.Tab("חיפוש רגיל"):
                    item_type = gr.Textbox(label="סוג הרהיט", placeholder="למשל: ספה", elem_id="regular-type")
                    max_budget = gr.Number(label="תקציב מקסימלי בש״ח", precision=2)
                    search_button = gr.Button("חיפוש", variant="primary", elem_id="regular-search")
                    result = gr.Textbox(label="תוצאה", interactive=False, elem_id="regular-result")
                    search_button.click(fn=_search, inputs=[item_type, max_budget], outputs=result)
    app.launch(inbrowser=True, css=CSS, footer_links=[], blocked_paths=[str(Path(__file__).resolve().parent.parent / ".env")])
