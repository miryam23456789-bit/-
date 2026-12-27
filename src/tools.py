"""Deterministic demo catalog and budget-checked online shopping tools."""
from decimal import Decimal, InvalidOperation
from itertools import product as combinations
from .catalog import normalize_item_type, search_by_item_type, SUPPORTED_STYLES


def _budget(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Invalid budget.") from exc
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Budget must be positive.")
    return amount


def _candidates(item_type, style=None, colors=None, shape=None):
    if normalize_item_type(item_type) is None:
        raise ValueError("Unsupported furniture type.")
    if style is not None and style not in SUPPORTED_STYLES:
        raise ValueError("Unsupported style.")
    products = search_by_item_type(item_type)
    if style is not None:
        products = [p for p in products if style in p.styles]
    if colors is not None:
        if not isinstance(colors, list) or not colors or len(colors) > 7 or any(not isinstance(c, str) or not c.strip() for c in colors):
            raise ValueError("Invalid colors.")
        allowed = {c.strip().casefold() for c in colors}
        products = [p for p in products if p.color.casefold() in allowed]
    if shape is not None:
        if shape not in ("round", "rectangular") or normalize_item_type(item_type) != "table":
            raise ValueError("Shape is supported only for coffee tables.")
        products = [p for p in products if p.shape == shape]
    return sorted(products, key=lambda p: (p.price, p.id))


def _details(product):
    return {
        "id": product.id,
        "name": product.name,
        "item_type": product.item_type,
        "price": float(product.price),
        "color": product.color,
        "dimensions": product.dimensions,
        "styles": list(product.styles),
        "demo": True,
        **({"material": product.material} if product.material else {}),
        **({"shape": product.shape} if product.shape else {}),
    }


def _design_score(product, style):
    # Project-authored heuristic, not an objective aesthetic measurement.
    return product.design_priority if style == "warm_modern" else 0


def _check_selection(selection):
    if selection not in ("lowest_price", "design"):
        raise ValueError("Invalid selection mode.")


def search_furniture(item_type: str, max_budget: float, style: str | None = None, colors: list[str] | None = None, shape: str | None = None, selection: str = "lowest_price") -> dict:
    budget = _budget(max_budget)
    candidates = [p for p in _candidates(item_type, style, colors, shape) if p.price <= budget]
    if not candidates:
        return {"found": False, "message": "No matching demo product within budget and requested filters."}
    _check_selection(selection)
    product = min(candidates, key=lambda p: (-_design_score(p, style), p.price, p.id)) if selection == "design" else candidates[0]
    return {"found": True, **_details(product), "remaining_budget": float(budget - product.price)}


def search_bundle(max_budget: float, item_types: list[str] | None = None, style: str | None = None, preferences: list[dict] | None = None, selection: str = "lowest_price") -> dict:
    budget = _budget(max_budget)
    # Preserve existing calls and Module 4 tests for sofa + rug.
    if item_types is None:
        item_types = ["sofa", "rug"]
    if not isinstance(item_types, list) or not 2 <= len(item_types) <= 7:
        raise ValueError("Choose between two and seven different furniture categories.")
    normalized = [normalize_item_type(kind) for kind in item_types]
    if any(kind is None for kind in normalized) or len(set(normalized)) != len(normalized):
        raise ValueError("Use distinct supported furniture categories.")
    filters = {}
    if preferences is not None:
        if not isinstance(preferences, list) or len(preferences) > len(normalized):
            raise ValueError("Invalid preferences.")
        for pref in preferences:
            if not isinstance(pref, dict) or set(pref) - {"item_type", "colors", "shape"}:
                raise ValueError("Invalid preference fields.")
            kind = normalize_item_type(pref.get("item_type"))
            if kind not in normalized or kind in filters:
                raise ValueError("Invalid preference category.")
            filters[kind] = {k: v for k, v in pref.items() if k != "item_type"}
    _check_selection(selection)
    candidate_groups = []
    for kind in normalized:
        candidates = _candidates(kind, style, **filters.get(kind, {}))
        if not candidates:
            return {"found": False, "message": f"No demo product matches category and requested filters: {kind}."}
        candidate_groups.append(candidates)
    selected = [group[0] for group in candidate_groups]
    minimum = sum((p.price for p in selected), Decimal("0"))
    if minimum > budget:
        return {"found": False, "message": "Combined price exceeds budget.", "minimum_total": float(minimum)}
    if selection == "design" and style == "warm_modern":
        # Exhaustive selection is small (at most 3 choices per category here).
        # Maximize style score under budget; break ties by lower cost.
        def cost(items):
            return sum((p.price for p in items), Decimal("0"))
        feasible = (items for items in combinations(*candidate_groups) if cost(items) <= budget)
        selected = min(feasible, key=lambda items: (-sum(_design_score(p, style) for p in items), cost(items), tuple(p.id for p in items)))
    total = sum((p.price for p in selected), Decimal("0"))
    return {"found": True, "products": [_details(p) for p in selected], "total_price": float(total), "remaining_budget": float(budget - total), "demo": True}

# Experimental online lookup: separate from the established design catalog.
def search_online_products(item_type, max_budget, style=None, *, candidate_pool=False):
    import math
    import os
    from pathlib import Path
    from urllib.parse import urlsplit
    import httpx
    from dotenv import load_dotenv

    budget = _budget(max_budget)
    kind = normalize_item_type(item_type)
    terms = {
        'sofa': ('ספה דו מושבית לסלון' if budget <= 3000 else 'ספה לסלון', ('ספה', 'ספות', 'ספת', 'סלון דו', 'סלון תלת', 'מערכת ישיבה', 'sofa', 'couch', 'loveseat')),
        'rug': ('שטיח לסלון', ('שטיח', 'rug', 'carpet')),
        'table': ('שולחן קפה לסלון', ('שולחן', 'שולחנות', 'coffee table')),
        'lamp': ('מנורת עמידה לסלון', ('מנורת עמידה', 'מנורת רצפה', 'מנורה עומדת', 'floor lamp')),
        'curtain': ('וילונות לסלון', ('וילון', 'וילונות')),
        'armchair': ('כורסה לסלון', ('כורס', 'כורסת')),
        'shelf': ('מדף קיר לסלון', ('מדף', 'מדפי', 'מדפים')),
    }
    styles = {'modern':'מודרני', 'warm_modern':'בז עץ טבעי', 'scandinavian':'סקנדינבי', 'rustic':'כפרי', 'minimalist':'מינימליסטי'}
    if kind not in terms or (style is not None and style not in styles):
        raise ValueError('Unsupported search filters.')
    query, keywords = terms[kind]
    # Keep the provider query broad; style is a soft preference, not a hard filter.
    # A single query per category keeps the free-tier usage bounded.
    style_hints = {
        'warm_modern': {
            'sofa': ('בז', 'טאופ', 'חול', 'שמנת', 'בד ארוג', 'פשתן', 'beige', 'taupe'),
            'rug': ('בז', 'חול', 'טאופ', 'ארוג', 'טקסטור', 'יוטה', 'טבעי', 'beige'),
            'table': ('אלון', 'עץ', 'עגול', 'טבעי', 'oak', 'wood'),
            'lamp': ('פליז', 'זהב', 'פשתן', 'בד', 'חם', 'brass'),
            'curtain': ('פשתן', 'בז', 'שמנת', 'חול', 'linen'),
            'armchair': ('זית', 'בז', 'טאופ', 'בד', 'olive'),
            'shelf': ('אלון', 'עץ', 'טבעי', 'oak'),
        },
    }
    hints = style_hints.get(style, {}).get(kind, ()) or ((styles[style],) if style else ())
    print('Shopping query:', kind, query, 'budget:', float(budget), 'style:', style)
    load_dotenv(Path(__file__).resolve().parent.parent / '.env', override=True)
    key = os.getenv('SERPAPI_API_KEY', '').strip()

    def fallback(reason):
        print('Online search fallback:', reason)
        item = search_furniture(kind, float(budget), style, selection='design' if style else 'lowest_price')
        return {'found': item['found'], 'source': 'demo', 'reason': reason,
                'products': [item] if item['found'] else []}

    def https_url(value):
        if not isinstance(value, str) or any(ord(c) < 32 for c in value):
            return ''
        try:
            parsed = urlsplit(value)
            if parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password:
                return value
        except ValueError:
            pass
        return ''

    if not key:
        return fallback('missing_key')
    try:
        response = httpx.get('https://serpapi.com/search.json', params={
            'engine':'google_shopping', 'q':query, 'gl':'il', 'hl':'he', 'api_key':key
        }, timeout=25.0)
        print('Shopping status:', response.status_code)
        if response.status_code != 200:
            return fallback('provider_error')
        data = response.json()
        if not isinstance(data, dict) or data.get('error'):
            return fallback('provider_error')
        rows = data.get('shopping_results', [])
        if not isinstance(rows, list):
            return fallback('invalid_response')
    except (httpx.HTTPError, ValueError, TypeError):
        # Do not print exception URLs: they can include the API key.
        return fallback('connection_error')
    results = []
    seen = set()
    rejected = {'missing_fields': 0, 'price_or_currency': 0, 'accessory_or_payment': 0, 'category': 0, 'link': 0, 'duplicate': 0}
    category_examples = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        title, shop, raw_price = (row.get(k) for k in ('title','source','price'))
        price = row.get('extracted_price')
        if not all(isinstance(x,str) and x.strip() for x in (title,shop,raw_price)):
            rejected['missing_fields'] += 1
            continue
        if type(price) not in (int,float) or not math.isfinite(price) or not 0 < price <= budget or '₪' not in raw_price:
            rejected['price_or_currency'] += 1
            continue
        import unicodedata
        text = ''.join(c for c in unicodedata.normalize('NFKD', title.casefold()) if not unicodedata.combining(c))
        if row.get('installment') or row.get('unit_price') or any(x in text for x in ('תשלומים','כיסוי לספה','כיסוי ספה','רגל לספה','רגליים לספה','דוגמית','כרית לספה','כריות לספה','sofa cover','sofa legs','slipcover','replacement cover')):
            rejected['accessory_or_payment'] += 1
            continue
        if not any(word in text for word in keywords):
            rejected['category'] += 1
            if len(category_examples) < 4:
                category_examples.append(title[:120])
            continue
        if kind == 'table' and (any(x in text for x in ('אוכל', 'dining')) or not any(x in text for x in ('קפה','סלון','coffee table'))):
            rejected['category'] += 1
            continue
        link = https_url(row.get('product_link')) or https_url(row.get('link'))
        if not link:
            rejected['link'] += 1
            continue
        signature = (' '.join(title.casefold().split()), shop.casefold().strip())
        if signature in seen:
            rejected['duplicate'] += 1
            continue
        seen.add(signature)
        results.append({'name':title[:300], 'item_type':kind, 'price':float(price),
                        'store':shop[:150], 'url':link, 'image_url':https_url(row.get('thumbnail')),
                        'demo':False})
    print('Shopping raw results:', len(rows), 'Rejected:', rejected)
    if category_examples:
        print('Category rejected examples:', category_examples)
    # Stable ranking: prefer visible style cues, preserve provider order on ties.
    results.sort(key=lambda item: -sum(h.casefold() in item['name'].casefold() for h in hints))
    print('Shopping matches:', len(results))
    if not results:
        return fallback('no_budget_matches')
    # Preserve search ranking rather than assuming cheapest means best design.
    return {'found':True, 'source':'online', 'products':results if candidate_pool else results[:3]}



def search_online_bundle(item_types, max_budget, style=None):
    """At most three provider calls. Choose one real offer per category under one budget."""
    from itertools import product
    budget = _budget(max_budget)
    if not isinstance(item_types, list) or not 2 <= len(item_types) <= 3:
        raise ValueError("Use two or three categories for the online pilot.")
    kinds = [normalize_item_type(kind) for kind in item_types]
    if None in kinds or len(set(kinds)) != len(kinds):
        raise ValueError("Use distinct supported categories.")
    if style is not None and style not in SUPPORTED_STYLES:
        raise ValueError("Unsupported style.")

    def fallback(reason):
        local = search_bundle(float(budget), kinds, style, selection="design" if style else "lowest_price")
        return {"found": local["found"], "source": "demo", "bundle": True,
                "reason": reason, "products": local.get("products", []),
                "total_price": local.get("total_price"), "remaining_budget": local.get("remaining_budget")}

    groups = []
    for kind in kinds:
        result = search_online_products(kind, float(budget), style, candidate_pool=True)
        if result.get("source") == "online" and result.get("found"):
            groups.append((kind, result["products"]))
        else:
            print("Online category unavailable:", kind, result.get("reason"))
    # Try full coverage first; if it is not affordable, keep as many real offers
    # as possible. Never silently mix demo and real products in a shopping cart.
    if not groups:
        return fallback("no_online_categories")
    def cost(items):
        return sum((Decimal(str(item["price"])) for _, item in items if item is not None), Decimal("0"))
    choices = [list(enumerate(group)) + [(0, None)] for _, group in groups]
    feasible = (items for items in product(*choices) if cost(items) <= budget)
    selected = min(feasible, key=lambda items: (
        -sum(item is not None for _, item in items),
        sum(rank for rank, item in items if item is not None), cost(items)), default=None)
    if selected is None or not any(item is not None for _, item in selected):
        return fallback("combined_online_price_exceeds_budget")
    products = [item for _, item in selected if item is not None]
    missing = [kind for kind in kinds if kind not in {item["item_type"] for item in products}]
    total = cost(selected)
    print("Online bundle selected:", [item["item_type"] for item in products], "missing:", missing)
    return {"found": True, "source": "online", "bundle": True,
            "partial": bool(missing), "missing_categories": missing,
            "products": products, "total_price": float(total), "remaining_budget": float(budget-total)}


# Local snapshot collected once with build_product_catalog.py. No API requests.
SAVED_TYPES = ("sofa", "rug", "table", "lamp", "ceiling_lamp", "desk_lamp", "armchair", "shelf", "plant", "curtain", "bed", "wall_art", "mirror", "chair", "dining_table", "cushion", "accessory")
SAVED_LABELS = dict(zip(SAVED_TYPES, ("ספה", "שטיח", "שולחן סלון", "מנורת עמידה", "תאורת תקרה", "מנורת שולחן", "כורסה", "מדף", "עציץ", "וילונות", "מיטה", "תמונת קיר", "מראה", "כיסא", "שולחן אוכל", "כרית נוי", "אקססוריז")))


def _snapshot_quality(row, living_bundle):
    """Reject obvious non-purchase listings and known undersized living-room rugs.

    Title-based dimensions are hints, not verified measurements. Unknown sizes
    remain eligible; the customer still needs to confirm fit before purchase.
    """
    import re
    name = row["name"]
    combined = (name + " " + row["store"]).casefold()
    if re.search(r"השכר[הת]|להשכרה|\brent(?:al|als)?\b|\bfor hire\b", combined):
        return False, "rental", ""
    dimensions = ""
    if row["item_type"] == "rug":
        # Recognize pairs such as 60x120, 160 × 230 cm, 120*170.
        # Do not interpret explicit metre/millimetre/inch units as centimetres.
        pairs = re.findall(r"(?<![\d.,])([1-9]\d{1,2})\s*[xX×*]\s*([1-9]\d{1,2})(?![\d.,])\s*(cm|ס[״\"׳']?מ|mm|מ[״\"׳']?מ|meters?|metres?|inch(?:es)?|in\b|m\b)?", name, flags=re.I)
        sizes = []
        for a,b,unit in pairs:
            if unit and unit.casefold() != "cm" and not unit.startswith("ס"):
                continue
            a,b = int(a),int(b)
            if 30 <= min(a,b) and max(a,b) <= 500:
                sizes.append((a,b))
        # Multiple sizes may be variants; don't assert which price applies.
        if len(sizes) == 1:
            a,b = sizes[0]
            dimensions = f"{a} × {b} cm (title hint)"
            if living_bundle and (min(a,b) < 100 or max(a,b) < 160):
                return False, "small_living_rug", dimensions
        elif living_bundle and sizes and all(min(a,b)<100 or max(a,b)<160 for a,b in sizes):
            return False, "small_living_rug", ""
    return True, "", dimensions


def search_saved_catalog(item_types, max_budget, style=None, *, colors=None, exclude_ids=(), living_context=False):
    """One to five categories; select under a shared budget from the saved snapshot."""
    import json
    from pathlib import Path
    from urllib.parse import urlsplit
    budget = _budget(max_budget)
    if (not isinstance(item_types, list) or not 1 <= len(item_types) <= 5
            or any(not isinstance(k, str) or k not in SAVED_TYPES for k in item_types)
            or len(set(item_types)) != len(item_types)):
        raise ValueError("Use one to five distinct saved catalog categories.")
    if style is not None and style not in (*SUPPORTED_STYLES, "boho"):
        raise ValueError("Unsupported style.")
    path = Path(__file__).resolve().parent.parent / "product_catalog.json"
    def empty(reason):
        return {"found": False, "source": "snapshot", "bundle": len(item_types)>1,
                "products": [], "missing_categories": item_types, "reason": reason}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schema_version") != 1 or not isinstance(data.get("products"), list):
            raise ValueError("Invalid schema")
    except (OSError, ValueError, TypeError, AttributeError):
        print("Saved catalog unavailable or invalid")
        return empty("catalog_unavailable")
    def safe_link(value):
        if not isinstance(value, str) or len(value)>4096 or any(ord(c)<32 for c in value):
            return False
        try:
            u = urlsplit(value)
            return u.scheme == "https" and bool(u.hostname) and not u.username and not u.password
        except ValueError:
            return False
    def tags(row, key):
        raw = row.get(key)
        return [x[:80] for x in raw if isinstance(x,str) and x.strip()][:12] if isinstance(raw,list) else []
    # These scores are title-derived hints, not a verified visual assessment.
    warm_colors = {"taupe", "beige", "cream", "brown", "olive", "gold"}
    warm_materials = {"oak", "wood", "linen", "brass", "jute", "fabric"}
    def score(row):
        if not style:
            return 0
        result = 6 * (style in row["styles"])
        if style == "warm_modern":
            result += 2 * ("modern" in row["styles"])
            result += 2 * bool(set(row["color_tags"]) & warm_colors)
            result += 3 * bool(set(row["material_tags"]) & warm_materials)
            result -= 2 * bool(set(row["color_tags"]) & {"white", "black"})
        elif style == "scandinavian":
            result += 2 * bool(set(row["color_tags"]) & {"beige", "cream", "white"})
            result += 2 * bool(set(row["material_tags"]) & {"oak", "wood", "linen"})
        return result
    groups = {k: [] for k in item_types}
    living_bundle = "rug" in item_types and (living_context or bool({"sofa", "table"} & set(item_types)))
    quality_rejected = {"rental": 0, "small_living_rug": 0}
    seen = set()
    for row in data["products"]:
        if not isinstance(row, dict) or not isinstance(row.get("item_type"), str) or row.get("item_type") not in groups or row.get("currency") != "ILS" or row.get("demo") is not False:
            continue
        if not all(isinstance(row.get(k),str) and row[k].strip() for k in ("id","name","store")):
            continue
        if row["id"] in seen or row["id"] in exclude_ids or not safe_link(row.get("url")) or not safe_link(row.get("image_url")):
            continue
        if type(row.get("price")) not in (int,float):
            continue
        try:
            price = _budget(row["price"])
        except ValueError:
            continue
        if price > budget:
            continue
        eligible, reason, dimensions = _snapshot_quality(row, living_bundle)
        if not eligible:
            quality_rejected[reason] += 1
            continue
        seen.add(row["id"])
        item = {k: row[k] for k in ("id","item_type","url","image_url")}
        item.update(name=row["name"][:300], store=row["store"][:150], price=float(price),
                    demo=False, source="google_shopping_snapshot", collected_at=str(row.get("collected_at") or "")[:40],
                    styles=tags(row,"styles"), color_tags=tags(row,"color_tags"), material_tags=tags(row,"material_tags"))
        if colors and not set(colors).intersection(item["color_tags"]):
            continue
        item.update(color=", ".join(item["color_tags"]), material=", ".join(item["material_tags"]), dimensions=dimensions)
        groups[row["item_type"]].append((score(item),price,item))
    print("Saved catalog loaded:", len(data["products"]), "Matching candidates:", {k:len(v) for k,v in groups.items()})
    print("Saved catalog quality rejected:", quality_rejected)
    if len(item_types)==1:
        choices = sorted(groups[item_types[0]],key=lambda x:(-x[0],x[1],x[2]["id"]))[:3]
        if not choices:
            return empty("no_budget_matches")
        return {"found":True,"source":"snapshot","products":[x[2] for x in choices]}
    # Dynamic programming: for each (coverage, style score) retain only
    # the cheapest partial bundle. Avoid a 60**5 Cartesian product.
    states = {(0,0): (Decimal("0"), [])}
    for kind in item_types:
        next_states = dict(states)  # skipping a category is allowed, explicitly reported
        for (count, points), (cost, chosen) in states.items():
            for rank, price, item in groups[kind]:
                total = cost + price
                key = (count+1, points+rank)
                if total <= budget and (key not in next_states or total < next_states[key][0]):
                    next_states[key] = (total, chosen+[item])
        states = next_states
    key = max(states, key=lambda k:(k[0],k[1],-states[k][0]))
    total, selected = states[key]
    if not selected:
        return empty("no_budget_matches")
    missing = [k for k in item_types if k not in {p["item_type"] for p in selected}]
    return {"found":True,"source":"snapshot","bundle":True,"partial":bool(missing),
            "missing_categories":missing,"products":selected,"total_price":float(total),"remaining_budget":float(budget-total)}


# Allowed title-derived color tags for replacing an existing selected product.
REPLACEMENT_COLORS = ("beige", "cream", "white", "sand", "taupe", "gray", "black", "brown", "green", "olive", "blue", "navy", "pink", "red", "gold", "yellow", "terracotta", "natural wood", "brass")


def replace_saved_product(current_plan, item_type, colors=None):
    """Replace one product in the stored plan, using the remaining shared budget.

    The existing plan comes from session state, never from model arguments.
    No matching replacement leaves the original plan unchanged.
    """
    from .design_plan import DesignPlan, PlanProduct
    def failure(reason):
        return {"found": False, "source": "snapshot", "replacement": True,
                "products": [], "reason": reason}
    if not isinstance(item_type, str) or item_type not in SAVED_TYPES:
        raise ValueError("Unknown replacement category.")
    if colors is not None and (not isinstance(colors, list) or not 1 <= len(colors) <= 5
            or any(not isinstance(c, str) or c not in REPLACEMENT_COLORS for c in colors)):
        raise ValueError("Invalid replacement colors.")
    if not current_plan:
        return failure("no_selected_plan")
    plan = DesignPlan.model_validate(current_plan)
    if plan.source != "snapshot" or plan.selection != "selected":
        return failure("no_selected_plan")
    old = next((p for p in plan.products if p.item_type == item_type), None)
    if old is None or not old.id:
        return failure("category_not_selected")
    retained = [p for p in plan.products if p.item_type != item_type]
    available = plan.budget - sum((p.price for p in retained), Decimal("0"))
    result = search_saved_catalog([item_type], available, plan.style, colors=colors,
                                  exclude_ids=(old.id,),
                                  living_context=bool({"sofa", "table"} & {p.item_type for p in retained}))
    if not result.get("found"):
        return failure(result.get("reason", "no_budget_matches"))
    candidate = result["products"][0]
    replacement = PlanProduct.model_validate(candidate)
    # Preserve order, identities and prices of every other selected product.
    products = [replacement if p.item_type == item_type else p for p in plan.products]
    updated = DesignPlan(budget=plan.budget, style=plan.style, source="snapshot",
                         products=products, missing_categories=plan.missing_categories)
    rows = [p.model_dump(mode="json") for p in updated.products]
    for row in rows:
        row["price"] = float(row["price"])
    return {"found": True, "source": "snapshot", "bundle": True, "replacement": True,
            "replaced_category": item_type, "old_product_id": old.id,
            "partial": bool(updated.missing_categories),
            "missing_categories": updated.missing_categories, "products": rows,
            "total_price": float(updated.total), "remaining_budget": float(updated.remaining)}


def format_online_results(result):
    """Render provider fields deterministically instead of letting the LLM invent URLs."""
    from urllib.parse import quote, urlsplit
    from .visualizer import is_product_thumbnail
    def clean(text):
        return ''.join(c for c in str(text) if c.isprintable() and c not in '<>[]`*_\\')
    def url(value):
        return quote(value, safe=':/?&=%#,+;@!$~.-')
    if result.get('source') == 'demo':
        text = 'לא התקבלו הצעות מתאימות מהחיפוש החיצוני. חלופה מהקטלוג להמחשה בלבד (לא מוצר מחנות):'
        for item in result['products']:
            text += f"\n- {clean(item['name'])} — {item['price']:,.2f} ₪ (מחיר דוגמה)"
        if result.get('bundle') and result.get('found'):
            text += f"\n\n**סה״כ להמחשה:** {result['total_price']:,.2f} ₪ | יתרה: {result['remaining_budget']:,.2f} ₪"
        return text if result['products'] else 'לא נמצאו הצעות מתאימות בתקציב, גם לא בקטלוג ההדגמה.'
    if result.get('source') == 'snapshot' and not result.get('found'):
        return ('המאגר המקומי חסר או לא תקין. אפשר לבקש חיפוש חי או קטלוג הדגמה.' if result.get('reason') == 'catalog_unavailable' else 'לא נמצאו מוצרים מתאימים במאגר השמור במסגרת התקציב. אפשר לבקש חיפוש חי או לשנות את הדרישות.')
    lines = ['**המוצר שנבחר — Google Shopping**'  if result.get('selected_single') else '**חבילת מוצרים — תוצאות Google Shopping**' if result.get('bundle') else '**אפשרויות לקנייה — תוצאות Google Shopping**']
    if result.get('partial'):
        lines[0] = '**חבילת מוצרים חלקית — תוצאות Google Shopping**'
    if result.get('source') == 'snapshot':
        lines[0] = lines[0].replace('תוצאות Google Shopping', 'המאגר השמור').replace('Google Shopping','המאגר השמור')
    for item in result['products']:
        host = urlsplit(item["url"]).hostname or ""
        link_label = "למוצר בגוגל" if host == "google.com" or host.startswith("www.google.") else "למוצר"
        line = f"- **{clean(item['name'])}** — {item['price']:,.2f} ₪ | {clean(item['store'])} | [{link_label}]({url(item['url'])})"
        if is_product_thumbnail(item.get('image_url')):
            line = f"![תמונת המוצר]({url(item['image_url'])})\n\n" + line
        elif item.get('image_url'):
            line += f" | [תמונת מוצר]({url(item['image_url'])})"
        lines.append(line)
    if result.get('bundle'):
        lines.append(f"**סה״כ מוצרים:** {result['total_price']:,.2f} ₪ | **יתרה:** {result['remaining_budget']:,.2f} ₪")
    if result.get('partial'):
        labels = {'sofa':'ספה','rug':'שטיח','table':'שולחן סלון','lamp':'מנורת עמידה','curtain':'וילונות','armchair':'כורסה','shelf':'מדף'}
        missing = ', '.join(SAVED_LABELS.get(k, k) for k in result['missing_categories'])
        lines.append('**לא נמצאה הצעה מתאימה במסגרת החבילה עבור:** ' + missing + '. הפריטים האלה אינם כלולים במחיר; אם תיווצר הדמיה, הריהוט הקיים בקטגוריות האלה יישמר ככל האפשר.')
    if result.get('source') == 'snapshot':
        dates = sorted({p.get('collected_at','')[:10] for p in result['products'] if p.get('collected_at')})
        lines.append('מחירים שנאספו מראש' + (' (' + ' / '.join(dates) + ')' if dates else '') + '; לא בדיקה בזמן אמת. התאמת הסגנון לפי תגיות משם המוצר בלבד.')
    lines.append('המחירים כפי שהוצגו בחיפוש; יש לבדוק מידה, זמינות, מחיר סופי ומשלוח בחנות.' + ('' if result.get('bundle') else ' אלה חלופות, לא סל מוצרים מצטבר.'))
    return '\n\n'.join(lines)
