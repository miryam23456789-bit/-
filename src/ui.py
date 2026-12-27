"""ממשק המשתמש של HomeMind AI."""

import gradio as gr
import inspect
import tempfile
import io
from html import escape
from urllib.parse import urlsplit
from PIL import Image
from pathlib import Path
from openai import OpenAIError
from src import catalog, chat, matcher
from src.design_plan import DesignPlan, summary_html, update_palette, palette_html
from src.llm import design_reply, design_reply_with_image
from src.visualizer import prepare_room_image, generate_room_design, VisualizationError, is_product_thumbnail

# עיצוב הממשק בלבד: צבעים, טיפוגרפיה ובועות השיחה.
CSS = """
.hm-plan {background:#fffdf8;border:1px solid #e4dfd4;border-radius:16px;padding:16px;text-align:right;color:#293c34;}
.hm-plan h3 {margin:0 0 5px;font-size:20px;}
.hm-plan h3 small,.hm-plan p {font-size:12px;color:#657267;}
.hm-metrics {display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:12px 0;}
.hm-metrics div {background:#f1eee5;border-radius:10px;padding:12px;}
.hm-metrics small,.hm-metrics strong {display:block;}
.hm-metrics strong {font-size:20px;margin-top:5px;direction:rtl;}
.hm-plan progress {width:100%;height:12px;accent-color:#63785d;}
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

CSS += """
#home-header {min-height:74px;padding:15px 24px;}
#home-header .brand {font-size:34px;}
#hm-shell {max-width:1560px !important;}
#workspace {align-items:flex-start !important;gap:16px !important;}
#chat-panel {flex:1 1 0 !important;min-width:300px !important;position:sticky;top:12px;}
#studio-panel {flex:2.1 1 0 !important;min-width:0 !important;gap:16px !important;}
.hm-plan {padding:18px 20px;}
.hm-plan progress {appearance:none;border:0;background:#deded0;border-radius:20px;overflow:hidden;}
.hm-plan progress::-webkit-progress-bar {background:#deded0;border-radius:20px;}
.hm-plan progress::-webkit-progress-value {background:#63785d;border-radius:20px;}
.hm-plan progress::-moz-progress-bar {background:#63785d;border-radius:20px;}
.hm-section-title {display:flex;align-items:center;gap:10px;direction:rtl;text-align:right;margin:2px 0 8px;}
.hm-section-title .hm-icon {width:34px;height:34px;background:#e7ebdf;border-radius:10px;display:grid;place-items:center;color:#4d674d;flex-shrink:0;}
.hm-icon svg {width:19px;height:19px;}
.hm-section-title h2 {font-size:19px;margin:0;color:#293c34;}
.hm-section-title p {font-size:12px;color:#657267;margin:3px 0 0;}
#room-comparison {gap:10px;direction:rtl;}
#room-comparison .block {border:1px solid #e4dfd4 !important;border-radius:12px !important;overflow:hidden;}
#room-comparison img {object-fit:contain !important;}
.hm-product-grid {display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;direction:rtl;}
.hm-product {border:1px solid #e4dfd4;background:#fffdf8;border-radius:14px;overflow:hidden;display:flex;flex-direction:column;min-width:0;}
.hm-product-image {position:relative !important; width:100% !important; height:180px !important; min-height:180px !important; max-height:180px !important; flex:0 0 180px !important; overflow:hidden !important; box-sizing:border-box; background:#f0ede5;display:flex;align-items:center;justify-content:center;color:#7c8875;text-align:center;}
.hm-product-image img {position:absolute !important; inset:0 !important; width:100% !important; height:100% !important; min-width:0 !important; min-height:0 !important; max-width:100% !important; max-height:100% !important; object-fit:contain !important; display:block !important; margin:0 !important; padding:6px !important; box-sizing:border-box !important;}
.hm-product-body {position:relative;z-index:1;background:#fffdf8;padding:12px;display:flex;flex-direction:column;gap:7px;flex:1;text-align:right;min-width:0;overflow-wrap:anywhere;}
.hm-product-category {color:#657267;font-size:11px;letter-spacing:.2px;}
.hm-product-name {font-size:14px;font-weight:700;line-height:1.45;color:#293c34;overflow-wrap:anywhere;}
.hm-product-store {color:#6e786c;font-size:12px;overflow-wrap:anywhere;}
.hm-product-price {font-size:21px;font-weight:700;color:#344b3b;margin-top:auto;}
.hm-product-link {display:flex;align-items:center;justify-content:center;gap:6px;border:1px solid #b8c4b0;border-radius:8px;padding:8px;color:#3c573d !important;text-decoration:none !important;font-size:12px;font-weight:600;}
.hm-product-link:hover {background:#e8ede1;}
.hm-product-meta {font-size:11px;color:#657267;line-height:1.5;overflow-wrap:anywhere;}
.hm-empty {border:1px dashed #d3d9cb;border-radius:12px;padding:24px;color:#657267;text-align:center;direction:rtl;background:#faf9f3;}
.hm-product-note {font-size:12px;color:#657267;line-height:1.6;text-align:right;direction:rtl;margin:10px 0 0;}
#room-upload {max-height:180px;}
@media(max-width:950px){#workspace {flex-direction:column-reverse !important;}#chat-panel,#studio-panel {width:100% !important;min-width:0 !important;position:static;} }
@media(max-width:500px){.hm-product-grid {grid-template-columns:repeat(auto-fit,minmax(140px,1fr));}.hm-product-image {height:135px !important;min-height:135px !important;max-height:135px !important;flex-basis:135px !important;}}
"""

CSS += """
.hm-palette {direction:rtl;text-align:right;background:#faf9f3;border:1px solid #e4dfd4;border-radius:14px;padding:12px;}
.hm-palette-grid {display:grid;grid-template-columns:repeat(auto-fit,minmax(80px,1fr));gap:9px;}
.hm-palette-cell {min-width:0;text-align:center;}
.hm-palette-color {height:64px;border:1px solid #00000014;border-radius:9px;}
.hm-palette-cell strong {display:block;color:#53654e;font-size:12px;margin:7px 0 0;letter-spacing:.4px;}
.hm-palette p {font-size:12px;line-height:1.5;color:#657267;margin:10px 0 0;}
"""

HEADER = """
<header id="home-header" dir="ltr">
    <div><div class="eyebrow">HOMEMIND / DESIGN STUDIO</div>
    <h1 class="brand">HomeMind AI</h1>
    <p class="tagline" dir="rtl" style="text-align:left">הבית שלך. הסגנון שלך. התקציב שלך.</p></div>
    <div class="hero-copy"><strong>הופכות רעיונות לבית אמיתי.</strong><span>עיצוב אישי · השראה · התאמה לתקציב</span></div>
</header>
"""

ICONS = {
    "palette": '<path d="M12 3a9 9 0 1 0 0 18h1a2 2 0 0 0 1.5-3.3 2 2 0 0 1 1.5-3.3h2a3 3 0 0 0 3-3c0-4.6-4-8.4-9-8.4Z"/><circle cx="7.5" cy="11" r=".8"/><circle cx="10" cy="7" r=".8"/><circle cx="15" cy="7" r=".8"/>',
    "chat": '<path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8A8.5 8.5 0 0 1 12.5 20a8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7a8.4 8.4 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.4 8.4 0 0 1 3.8-.9H13a8.5 8.5 0 0 1 8 8z"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/>',
    "bag": '<path d="M6 7h12l2 14H4L6 7Z"/><path d="M9 9V6a3 3 0 0 1 6 0v3"/>',
    "link": '<path d="M13 5h6v6M19 5l-9 9"/><path d="M19 13v6H5V5h6"/>',
}
LABELS = {"sofa":"ספות", "rug":"שטיחים", "table":"שולחנות סלון", "lamp":"מנורות עמידה", "curtain":"וילונות", "armchair":"כורסאות", "shelf":"מדפים", "ceiling_lamp":"תאורת תקרה", "desk_lamp":"מנורות שולחן", "plant":"עציצים", "bed":"מיטות", "wall_art":"אמנות קיר", "mirror":"מראות", "chair":"כיסאות", "dining_table":"שולחנות אוכל", "cushion":"כריות", "accessory":"אקססוריז"}


def _icon(name):
    return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">' + ICONS[name] + '</svg>'


def _heading(icon, title, subtitle):
    return f'<div class="hm-section-title"><span class="hm-icon">{_icon(icon)}</span><div><h2>{escape(title)}</h2><p>{escape(subtitle)}</p></div></div>'


def _safe_product_link(value):
    if not isinstance(value, str) or len(value) > 4096 or any(ord(c) < 32 for c in value):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password:
            return value
    except ValueError:
        pass
    return None


def _product_cards(plan_data):
    if not plan_data:
        return '<div class="hm-empty">כאן יוצגו המוצרים שהסוכן יבחר עבורך, כולל תמונות, מחירים וקישורים.</div>'
    plan = DesignPlan.model_validate(plan_data)
    cards = []
    for item in plan.products:
        image = '<span>אין תמונת מוצר זמינה</span>'
        if not item.demo and is_product_thumbnail(item.image_url):
            image = f'<img src="{escape(item.image_url, quote=True)}" alt="{escape(item.name, quote=True)}" loading="lazy" referrerpolicy="no-referrer">'
        source = 'מוצר הדגמה · לא למכירה' if item.demo else (item.store or 'חנות לא ידועה')
        link = ''
        safe = _safe_product_link(item.url) if not item.demo else None
        if safe:
            host = urlsplit(safe).hostname or ''
            label = 'למוצר בגוגל' if host == 'google.com' or host.startswith('www.google.') else 'למקור המוצר'
            link = f'<a class="hm-product-link" href="{escape(safe, quote=True)}" target="_blank" rel="noopener noreferrer">{escape(label)} ↗</a>'
        details = ' · '.join(escape(v) for v in (item.color, item.material, item.dimensions) if v)
        cards.append(f'<article class="hm-product"><div class="hm-product-image">{image}</div><div class="hm-product-body"><div class="hm-product-category">{escape(LABELS.get(item.item_type,item.item_type))}</div><div class="hm-product-name">{escape(item.name)}</div><div class="hm-product-store">{escape(source)}</div><div class="hm-product-meta">{details}</div><div class="hm-product-price">{item.price:,.2f} ₪</div>{link}</div></article>')
    note = 'מחירי הדגמה בלבד; אינם הצעות רכישה.' if plan.source == 'demo' else 'מחירים שנאספו מראש; אינם מעודכנים בזמן אמת.' if plan.source == 'snapshot' else 'מחירים מתוצאות החיפוש; אינם מאומתים בחנות.'
    if plan.source != 'demo':
        dates = sorted({p.collected_at[:10] for p in plan.products if p.collected_at})
        if dates:
            note += ' תאריך איסוף: ' + ', '.join(escape(d) for d in dates) + '.'
        note += ' יש לבדוק מידה, זמינות, מחיר סופי ומשלוח. התמונות הן ממקור החיפוש.'
    if plan.selection == 'alternatives':
        note += ' אלה חלופות לבחירה, לא סל קניות מצטבר.'
    return '<div class="hm-product-grid">' + ''.join(cards) + '</div><p class="hm-product-note">' + note + '</p>'


def _studio_outputs(text, upload, display, state):
    plan = state.get("plan")
    original = None
    if state.get("room_bytes"):
        with Image.open(io.BytesIO(state["room_bytes"])) as room:
            original = room.copy()
    preview = state.get("preview_path")
    if preview and not Path(preview).is_file():
        preview = None
    status = 'הדמיה רעיונית, לא צילום של המוצרים או אישור מידות.' if preview else 'ההדמיה תופיע כאן לאחר בקשת עיצוב עם תמונה.'
    if preview and plan and not plan.get("render_path"):
        status += ' ההדמיה אינה משויכת להצעת המוצרים הנוכחית.'
    return text, upload, display, state, summary_html(plan), _product_cards(plan), original, preview, status, palette_html(plan, preview)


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
            "latest_image": None, "generated_files": [], "plan": None, "preview_path": None}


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
        return _studio_outputs("", None, display, state)
    if not user_text:
        user_text = "נתחי את החדר, הציעי כיוון עיצובי והציגי הדמיה."
    display_text = ("📷 צורפה תמונה\n\n" if image_path else "") + user_text
    room_bytes = state.get("room_bytes")
    latest_image = state.get("latest_image")
    generated_files = list(state.get("generated_files", []))
    generated_path = None
    image_error = None
    proposal = None
    proposal_count = 0
    replaced_category = None

    def capture_plan(name, arguments, result):
        nonlocal proposal, proposal_count, replaced_category
        try:
            candidate = DesignPlan.from_tool(name, arguments, result)
            if candidate is not None:
                proposal = candidate
                proposal_count += 1
                replaced_category = result.get("replaced_category") if result.get("replacement") else None
        except (ValueError, TypeError, KeyError):
            print("DesignPlan: rejected invalid tool result")

    try:
        if image_path:
            room_bytes = prepare_room_image(image_path)
            # A newly uploaded room is not a revision of an older room.
            latest_image = None
    except (ValueError, OSError):
        gr.Warning("לא ניתן לעבד את התמונה. בחרי JPG, PNG או WEBP עד 5MB.")
        return _studio_outputs(user_text, image_path, display, state)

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
            return {"generated": True, "message": "The conceptual image is displayed in the studio preview. It is not a verified product photo or a precise floor plan."}
        except VisualizationError as error:
            image_error = str(error)
        except (OSError, ValueError):
            image_error = "לא ניתן היה לעבד את ההדמיה."
        return {"generated": False, "message": image_error}

    image_tool = render_tool if room_bytes else None
    try:
        if image_path:
            answer, history = design_reply_with_image(user_text, image_path, history, image_tool=image_tool, plan_sink=capture_plan)
        else:
            answer, history = design_reply(user_text, history, image_tool=image_tool, plan_sink=capture_plan, current_plan=state.get("plan"))
    except OpenAIError as error:
        print("AI error:", type(error).__name__, getattr(error, "status_code", None))
        gr.Warning("אירעה שגיאה בחיבור לבינה המלאכותית. נסי שוב.")
        return _studio_outputs(user_text, image_path, display, state)
    except (ValueError, OSError):
        gr.Warning("לא ניתן לעבד את התמונה או הבקשה.")
        return _studio_outputs(user_text, image_path, display, state)
    if image_error and not generated_path:
        # A failed image request remains visible even if the language model is vague.
        if image_error not in answer:
            answer += "\n\n**ההדמיה לא נוצרה:** " + image_error
    display.append({"role": "user", "content": display_text})
    plan_data = None if image_path else state.get("plan")
    if proposal is not None:
        # A same-turn render is only associated with a proposal when it is
        # unambiguous. Never attach old images to a new shopping proposal.
        if generated_path and proposal.selection == "selected" and (proposal.source in ("online", "snapshot") or proposal_count == 1):
            proposal.render_path = generated_path
        plan_data = update_palette(proposal).model_dump(mode="json")
    elif generated_path and plan_data:
        # A new conceptual image is not proof it matches older selected products.
        plan_data = update_palette(DesignPlan.model_validate(dict(plan_data, render_path=None, palette=[], palette_source=None))).model_dump(mode="json")
    # The visible studio uses structured results, not duplicated markdown links.
    # Keep the full model reply in history for follow-up questions.
    if proposal is not None:
        count = len(proposal.products)
        if replaced_category:
            from .tools import SAVED_LABELS
            answer = f"החלפתי את הפריט בקטגוריה {SAVED_LABELS.get(replaced_category, replaced_category)}. יתר הפריטים נשמרו והתקציב הכולל נשאר ללא שינוי."
        elif proposal.selection == "alternatives":
            answer = f"מצאתי {count} חלופות. אפשר לראות את התמונות והמחירים בכרטיסי המוצרים."
        else:
            answer = f"בחרתי {count} פריטים במסגרת התקציב. תוכנית הרכישות והמחירים מופיעים בסטודיו."
        if proposal.missing_categories:
            answer += " לא נמצאו פריטים מתאימים בכל הקטגוריות; הפירוט מופיע בסיכום התקציב."
        if generated_path:
            answer += " ההדמיה החדשה מוכנה באזור לפני ואחרי."
        elif image_error:
            answer += " לא נוצרה הדמיה חדשה: " + image_error
        elif not room_bytes:
            answer += " ליצירת הדמיה אישית אפשר לצרף תמונת חדר."
    elif generated_path:
        answer = "ההדמיה החדשה מוכנה באזור לפני ואחרי. אפשר לבקש שינוי נוסף."
    display.append({"role": "assistant", "content": answer})
    preview_path = generated_path or (None if image_path or proposal is not None else state.get("preview_path"))
    new_state = {"display": display, "history": history, "room_bytes": room_bytes,
                 "latest_image": latest_image, "generated_files": generated_files, "plan": plan_data, "preview_path": preview_path}
    return _studio_outputs("", None, display, new_state)


def _reset_chat(state):
    _cleanup_state(state)
    return _studio_outputs("", None, [], _initial_state())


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
                    plan_summary = gr.HTML(summary_html(None), elem_id="plan-summary")
                    with gr.Row(elem_id="workspace"):
                        with gr.Column(scale=1, min_width=300, elem_id="chat-panel"):
                            gr.HTML(_heading("chat", "המעצבת האישית", "בקשי שינוי, ייעוץ או חבילת מוצרים"))
                            chatbot = gr.Chatbot(
                                label="HomeMind AI", show_label=False, height=330,
                                layout="bubble", rtl=True, elem_id="design-chat",
                                placeholder="<div dir='rtl' style='text-align:center;padding:20px;color:#53654e'><h3>בואי נעצב את הבית שלך</h3><p>ספרי לי מה תרצי לשנות ובאיזה תקציב.</p></div>",
                                **chatbot_options,
                            )
                            user_text = gr.Textbox(label="מה תרצי לשנות?", placeholder="סלון מודרני וחמים עד 4,000 ₪...", lines=2, elem_id="room-input")
                            with gr.Accordion("צירוף או החלפת תמונת החדר", open=True):
                                room_image = gr.Image(label="תמונת החדר", type="filepath", sources=["upload"], height=160, elem_id="room-upload")
                                gr.Markdown("התמונה נשלחת ל-Gemini לניתוח ול-Cloudflare אם מבקשים הדמיה.", elem_id="privacy-note")
                            with gr.Row():
                                send_button = gr.Button("שליחה  ↗", variant="primary", elem_id="send-design", scale=2)
                                reset_button = gr.Button("שיחה חדשה", elem_id="new-design")
                        with gr.Column(scale=2, min_width=300, elem_id="studio-panel"):
                            gr.HTML(_heading("image", "החדר שלך · לפני ואחרי", "תמונת החדר המקורי לצד ההדמיה האחרונה"))
                            with gr.Row(elem_id="room-comparison"):
                                original = gr.Image(label="לפני · החדר המקורי", interactive=False, height=300)
                                preview = gr.Image(label="אחרי · הדמיית עיצוב", interactive=False, height=300)
                            preview_status = gr.Markdown("ההדמיה תופיע כאן לאחר בקשת עיצוב עם תמונה.", elem_id="demo-note")
                            gr.HTML(_heading("palette", "פלטת הצבעים שלך", "הגוונים של ההדמיה או הצעה לפי הסגנון והפריטים"))
                            palette_panel = gr.HTML(palette_html(), elem_id="design-palette")
                            gr.HTML(_heading("bag", "הפריטים שנבחרו", "תמונות, חנויות ומחירים במקום רשימת קישורים בצ׳אט"))
                            product_cards = gr.HTML(_product_cards(None), elem_id="product-cards")
                    outputs = [user_text, room_image, chatbot, state, plan_summary, product_cards, original, preview, preview_status, palette_panel]
                    gr.on(triggers=[send_button.click, user_text.submit], fn=_chat_turn,
                          inputs=[user_text, room_image, state], outputs=outputs,
                          concurrency_id="design-session", concurrency_limit=1)
                    reset_button.click(fn=_reset_chat, inputs=[state], outputs=outputs, concurrency_id="design-session", concurrency_limit=1)
                    if hasattr(chatbot, "clear"):
                        chatbot.clear(fn=_reset_chat, inputs=[state], outputs=outputs, concurrency_id="design-session", concurrency_limit=1)
                with gr.Tab("חיפוש רגיל"):
                    item_type = gr.Textbox(label="סוג הרהיט", placeholder="למשל: ספה", elem_id="regular-type")
                    max_budget = gr.Number(label="תקציב מקסימלי בש״ח", precision=2)
                    search_button = gr.Button("חיפוש", variant="primary", elem_id="regular-search")
                    result = gr.Textbox(label="תוצאה", interactive=False, elem_id="regular-result")
                    search_button.click(fn=_search, inputs=[item_type, max_budget], outputs=result)
    app.launch(inbrowser=True, css=CSS, footer_links=[], blocked_paths=[str(Path(__file__).resolve().parent.parent / ".env")])
