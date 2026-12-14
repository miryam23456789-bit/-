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
def search_bundle(max_budget: float) -> dict:

    budget = Decimal(str(max_budget))

    if not budget.is_finite() or budget <= 0:
        raise ValueError("Budget must be positive.")

    selected_products = []

    for item_type in ["sofa", "rug"]:

        products = search_by_item_type(item_type)

        if not products:
            return {
                "found": False,
                "message": "Product not available."
            }

        cheapest = min(
            products,
            key=lambda product: product.price
        )

        selected_products.append(cheapest)

    total_price = sum(
        product.price
        for product in selected_products
    )

    if total_price > budget:
        return {
            "found": False,
            "message": "Combined price exceeds budget."
        }

    return {
        "found": True,
        "products": [
            {
                "name": product.name,
                "price": float(product.price)
            }
            for product in selected_products
        ],
        "total_price": float(total_price),
        "remaining_budget": float(budget - total_price)
    }