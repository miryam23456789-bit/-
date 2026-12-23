"""Module 3 structured design state; totals are computed from tool data, not prose."""
from decimal import Decimal
from typing import Literal
from html import escape
from pathlib import Path
from PIL import Image, ImageOps
import re
from math import dist
from pydantic import BaseModel, Field, model_validator


class PlanProduct(BaseModel):
    id: str | None = None
    name: str
    item_type: str
    price: Decimal = Field(gt=0, allow_inf_nan=False)
    demo: bool
    store: str | None = None
    url: str | None = None
    image_url: str | None = None
    color: str = ""
    dimensions: str = ""
    material: str = ""
    shape: str = ""
    styles: list[str] = Field(default_factory=list)
    collected_at: str | None = None


class DesignPlan(BaseModel):
    budget: Decimal = Field(gt=0, allow_inf_nan=False)
    style: str | None = None
    source: Literal["demo", "online", "snapshot"]
    selection: Literal["selected", "alternatives"] = "selected"
    products: list[PlanProduct]
    missing_categories: list[str] = Field(default_factory=list)
    palette: list[str] = Field(default_factory=list)
    palette_source: Literal["render", "suggested"] | None = None
    action_steps: list[str] = Field(default_factory=list)
    render_path: str | None = None

    @property
    def total(self) -> Decimal | None:
        if self.selection == "alternatives":
            return None
        return sum((p.price for p in self.products), Decimal("0"))

    @property
    def remaining(self) -> Decimal | None:
        return None if self.total is None else self.budget - self.total

    @model_validator(mode="after")
    def validate_plan(self):
        if not self.products:
            raise ValueError("Empty design proposal")
        if any(p.demo != (self.source == "demo") for p in self.products):
            raise ValueError("Mixed product sources")
        if any(p.price > self.budget for p in self.products):
            raise ValueError("Product exceeds budget")
        if self.selection == "selected":
            if self.total > self.budget:
                raise ValueError("Plan exceeds budget")
            if len({p.item_type for p in self.products}) != len(self.products):
                raise ValueError("Duplicate selected categories")
        return self

    @classmethod
    def from_tool(cls, tool_name, arguments, result):
        if not result.get("found"):
            return None
        source = result.get("source", "demo")
        rows = result.get("products", [result] if "price" in result else [])
        alternatives = tool_name in ("search_online_products", "search_saved_catalog") and source in ("online", "snapshot") and not result.get("bundle")
        return cls(budget=arguments["max_budget"], style=arguments.get("style"),
                   source=source, selection="alternatives" if alternatives else "selected",
                   products=[PlanProduct.model_validate(row) for row in rows],
                   missing_categories=result.get("missing_categories", []))


def summary_html(plan_data):
    """Small live dashboard; larger studio layout is a separate development step."""
    if not plan_data:
        return '<div class="hm-plan" dir="rtl"><h3>תיק העיצוב שלי</h3><p>ספרי לנו על החדר, הסגנון והתקציב. כאן יופיע סיכום ההצעה לאחר בחירת מוצרים.</p></div>'
    plan = DesignPlan.model_validate(plan_data)
    def money(value):
        return '—' if value is None else f'{value:,.2f} ₪'
    styles = {"modern":"מודרני", "warm_modern":"מודרני וחמים", "scandinavian":"סקנדינבי", "rustic":"כפרי", "minimalist":"מינימליסטי"}
    label = 'מחירי הדגמה בלבד' if plan.source == 'demo' else 'מחירים מהמאגר השמור, לא מעודכנים בזמן אמת' if plan.source == 'snapshot' else 'מחירים מתוצאות החיפוש, לא מאומתים בחנות'
    status = 'חלופות – לא סל מצטבר' if plan.selection == 'alternatives' else 'הצעת מוצרים נוכחית'
    values = [('התקציב', money(plan.budget)), ('עלות הפריטים', money(plan.total)), ('יתרה', money(plan.remaining)), ('מספר פריטים' if plan.total is not None else 'מספר חלופות', str(len(plan.products)))]
    metrics = ''.join(f'<div><small>{k}</small><strong>{v}</strong></div>' for k,v in values)
    bar = '' if plan.total is None else f'<progress max="100" value="{float(plan.total / plan.budget * 100):.2f}"></progress>'
    missing = ''
    if plan.missing_categories:
        kinds = {'sofa':'ספה','rug':'שטיח','table':'שולחן','lamp':'מנורה','curtain':'וילון','armchair':'כורסה','shelf':'מדף'}
        missing = '<p>לא נמצאו: ' + escape(', '.join(kinds.get(k,k) for k in plan.missing_categories)) + '</p>'
    style = escape(styles.get(plan.style, plan.style or 'לא הוגדר'))
    return f'<div class="hm-plan" dir="rtl"><h3>תיק העיצוב שלי <small>· {status}</small></h3><p>סגנון: {style} · {label}</p><div class="hm-metrics">{metrics}</div>{bar}{missing}</div>'


# A proposed palette uses known product tags, not guessed exact product colors.
_COLOR_HEX = {
    "beige":"#D8C5A8", "taupe":"#A69A89", "sand":"#DCC9AC",
    "cream":"#F2E8D5", "white":"#F6F4EE", "gray":"#858789", "grey":"#858789",
    "black":"#303133", "brown":"#805D43", "natural wood":"#AC8054",
    "wood":"#AC8054", "oak":"#B38B60", "olive":"#788065", "green":"#70846C",
    "blue":"#617D98", "navy":"#354B68", "terracotta":"#B76E53", "pink":"#C999A1",
    "red":"#9D4E45", "yellow":"#D2B25D", "gold":"#B5985F", "brass":"#B5985F",
    "linen":"#E4D7C4", "cognac":"#A46944", "marble":"#E7E5E0",
}
_STYLE_COLORS = {
    "warm_modern":["sand","taupe","oak","olive","brass"],
    "modern":["white","gray","black","wood","beige"],
    "scandinavian":["white","cream","oak","green","gray"],
    "rustic":["cream","wood","brown","olive","terracotta"],
    "minimalist":["white","beige","gray","black","oak"],
    "industrial":["gray","black","brown","wood","cream"],
    "boho":["sand","terracotta","olive","cream","wood"],
}
_HEX = re.compile(r"#[0-9a-fA-F]{6}\Z")


def suggested_palette(plan):
    """Create a coordinated suggestion from available tags and the selected style."""
    tags = []
    if plan.selection == "selected":
        for product in plan.products:
            tags.extend(part.strip().casefold() for part in (product.color or "").split(","))
        for product in plan.products:
            tags.extend(part.strip().casefold() for part in (product.material or "").split(","))
    style = (plan.style or "").strip().casefold().replace("-", "_").replace(" ", "_")
    tags += _STYLE_COLORS.get(style, [])
    return list(dict.fromkeys(_COLOR_HEX[tag] for tag in tags if tag in _COLOR_HEX))[:5]


def render_palette(path):
    """Sample dominant, distinct RGB colors from a completed conceptual render."""
    try:
        if not path or not Path(path).is_file():
            return []
        with Image.open(path) as image:
            small = ImageOps.exif_transpose(image).convert("RGB")
            small.thumbnail((180, 180))
            quant = small.quantize(colors=16)
            colors = quant.getpalette()
            counts = sorted(quant.getcolors() or [], reverse=True)
            candidates = [(count, tuple(colors[i*3:i*3+3])) for count, i in counts]
    except (OSError, ValueError, TypeError, Image.DecompressionBombError):
        return []
    # A minimum share limits tiny artifacts; separation avoids near-identical swatches.
    total = sum(count for count, _ in candidates)
    chosen = []
    for threshold in (46, 25):
        for count, rgb in candidates:
            if count < total * .015 or rgb in chosen:
                continue
            if all(dist(rgb, previous) >= threshold for previous in chosen):
                chosen.append(rgb)
            if len(chosen) == 5:
                break
        if len(chosen) == 5:
            break
    return ['#%02X%02X%02X' % rgb for rgb in chosen]


def update_palette(plan):
    """Persist colors in DesignPlan for UI and future export; no external calls."""
    colors = render_palette(plan.render_path)
    plan.palette = colors or suggested_palette(plan)
    plan.palette_source = "render" if colors else "suggested" if plan.palette else None
    return plan


def palette_html(plan_data=None, preview_path=None):
    if plan_data:
        plan = DesignPlan.model_validate(plan_data)
        colors = plan.palette
        source = plan.palette_source
        if not colors or not source:
            update_palette(plan)
            colors, source = plan.palette, plan.palette_source
    else:
        colors = render_palette(preview_path)
        source = "render" if colors else None
    colors = [c.upper() for c in colors if isinstance(c,str) and _HEX.fullmatch(c)][:5]
    if not colors:
        return '<div class="hm-empty">פלטת הצבעים תופיע לאחר בחירת סגנון ופריטים או יצירת הדמיה.</div>'
    note = ('גוונים שחולצו מההדמיה האחרונה המשויכת לעיצוב. לא דגימות צבע מדויקות של המוצרים.' if source == 'render'
            else 'פלטה מוצעת לפי הסגנון ותגיות המוצרים הזמינות; אינה צבע מאומת של מוצר.')
    cards = ''.join(f'<div class="hm-palette-cell"><div class="hm-palette-color" style="background:{c}" aria-label="{c}"></div><strong dir="ltr">{c}</strong></div>' for c in colors)
    return '<div class="hm-palette" dir="rtl"><div class="hm-palette-grid">'+cards+'</div><p>'+note+'</p></div>'
