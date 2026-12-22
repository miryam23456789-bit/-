"""Deterministic catalog tools. No model calculations or live shopping."""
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
        'sofa': ('ספה לסלון', ('ספה', 'ספות', 'ספת')),
        'rug': ('שטיח לסלון', ('שטיח',)),
        'table': ('שולחן קפה לסלון', ('שולחן', 'שולחנות')),
        'lamp': ('מנורת עמידה לסלון', ('מנורת עמידה', 'מנורת רצפה', 'מנורה עומדת')),
        'curtain': ('וילונות לסלון', ('וילון', 'וילונות')),
        'armchair': ('כורסה לסלון', ('כורס', 'כורסת')),
        'shelf': ('מדף קיר לסלון', ('מדף', 'מדפי', 'מדפים')),
    }
    styles = {'modern':'מודרני', 'warm_modern':'בז עץ טבעי', 'scandinavian':'סקנדינבי', 'rustic':'כפרי', 'minimalist':'מינימליסטי'}
    if kind not in terms or (style is not None and style not in styles):
        raise ValueError('Unsupported search filters.')
    query, keywords = terms[kind]
    if style:
        query += ' ' + styles[style]
    load_dotenv(Path(__file__).resolve().parent.parent / '.env', override=True)
    key = os.getenv('SERPAPI_API_KEY', '').strip()

    def fallback(reason):
        print('Online search fallback:', reason)
        item = search_furniture(kind, float(budget), style)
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
    for row in rows:
        if not isinstance(row, dict):
            continue
        title, shop, raw_price = (row.get(k) for k in ('title','source','price'))
        price = row.get('extracted_price')
        if not all(isinstance(x,str) and x.strip() for x in (title,shop,raw_price)):
            continue
        if type(price) not in (int,float) or not math.isfinite(price) or not 0 < price <= budget or '₪' not in raw_price:
            continue
        if row.get('installment') or row.get('unit_price') or any(x in title for x in ('תשלומים','כיסוי לספה','כיסוי ספה','רגל לספה','רגליים לספה','דוגמית')):
            continue
        if not any(word in title for word in keywords):
            continue
        if kind == 'table' and ('אוכל' in title or not any(x in title for x in ('קפה','סלון'))):
            continue
        link = https_url(row.get('product_link')) or https_url(row.get('link'))
        if not link:
            continue
        signature = (' '.join(title.casefold().split()), shop.casefold().strip())
        if signature in seen:
            continue
        seen.add(signature)
        results.append({'name':title[:300], 'item_type':kind, 'price':float(price),
                        'store':shop[:150], 'url':link, 'image_url':https_url(row.get('thumbnail')),
                        'demo':False})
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
        if result.get("source") != "online" or not result.get("found"):
            return fallback("incomplete_online_bundle")
        groups.append(result["products"])
    # Provider order approximates relevance. It does not establish style or fit.
    # Search over full candidate groups, not merely their first three results.
    def cost(items):
        return sum((Decimal(str(item["price"])) for _, item in items), Decimal("0"))
    feasible = (items for items in product(*(list(enumerate(group)) for group in groups)) if cost(items) <= budget)
    selected = min(feasible, key=lambda items: (sum(rank for rank, _ in items), cost(items)), default=None)
    if selected is None:
        return fallback("combined_online_price_exceeds_budget")
    total = cost(selected)
    return {"found": True, "source": "online", "bundle": True,
            "products": [item for _, item in selected], "total_price": float(total),
            "remaining_budget": float(budget-total)}

def format_online_results(result):
    """Render provider fields deterministically instead of letting the LLM invent URLs."""
    from urllib.parse import quote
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
    lines = ['**המוצר שנבחר — Google Shopping**' if result.get('selected_single') else '**חבילת מוצרים — תוצאות Google Shopping**' if result.get('bundle') else '**אפשרויות לקנייה — תוצאות Google Shopping**']
    for item in result['products']:
        line = f"- **{clean(item['name'])}** — {item['price']:,.2f} ₪ | {clean(item['store'])} | [למוצר בגוגל]({url(item['url'])})"
        if item['image_url']:
            line += f" | [תמונת מוצר]({url(item['image_url'])})"
        if is_product_thumbnail(item.get('image_url')):
            line = f"![תמונת המוצר]({url(item['image_url'])})\n\n" + line
        lines.append(line)
    if result.get('bundle'):
        lines.append(f"**סה״כ מוצרים:** {result['total_price']:,.2f} ₪ | **יתרה:** {result['remaining_budget']:,.2f} ₪")
    lines.append('המחירים כפי שהוצגו בחיפוש; יש לבדוק מידה, זמינות, מחיר סופי ומשלוח בחנות.' + ('' if result.get('bundle') else ' אלה חלופות, לא סל מוצרים מצטבר.'))
    return '\n\n'.join(lines)
