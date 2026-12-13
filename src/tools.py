from decimal import Decimal, InvalidOperation

from .catalog import search_by_item_type
from .matcher import find_one_within_budget


def search_furniture(item_type: str, max_budget: float) -> dict:

    if item_type not in ("sofa", "rug"):
        raise ValueError("Unsupported furniture type.")

    try:
        budget = Decimal(str(max_budget))
    except InvalidOperation:
        raise ValueError("Invalid budget.")

    if not budget.is_finite() or budget <= 0:
        raise ValueError("Budget must be positive.")

    products = search_by_item_type(item_type)

    result = find_one_within_budget(products, budget)

    if result.product is None:
        return {
            "found": False,
            "message": "No matching product within budget."
        }

    return {
        "found": True,
        "name": result.product.name,
        "item_type": result.product.item_type,
        "price": float(result.product.price)
    }