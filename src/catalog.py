"""Local demonstration catalog. All prices and specifications are examples."""
from dataclasses import dataclass
from decimal import Decimal

SUPPORTED_TYPES = ("sofa", "rug", "table", "lamp", "curtain", "armchair", "shelf")
SUPPORTED_STYLES = ("modern", "warm_modern", "scandinavian", "rustic", "minimalist")

@dataclass(frozen=True)
class Product:
    id: str
    name: str
    item_type: str
    price: Decimal
    color: str = ""
    dimensions: str = ""
    styles: tuple[str, ...] = ()
    shape: str = ""
    material: str = ""
    design_priority: int = 0


def _product(id, name, item_type, price, color, dimensions, styles, shape="", material="", design_priority=0):
    return Product(id, name, item_type, Decimal(str(price)), color, dimensions, styles, shape, material, design_priority)

# Synthetic examples, not offers from stores. Keep original sofa/rug prices.
_PRODUCTS = [
    _product("sofa-1", "Modern Sofa", "sofa", 700, "gray", "180 x 85 x 85 cm", ("modern", "warm_modern", "minimalist")),
    _product("sofa-2", "Sand Linen Sofa", "sofa", 1250, "beige", "210 x 90 x 85 cm", ("warm_modern", "scandinavian"), material="sand-toned linen-look upholstery", design_priority=3),
    _product("sofa-3", "Compact Taupe Sofa", "sofa", 1080, "taupe", "180 x 85 x 82 cm", ("modern", "warm_modern", "scandinavian"), material="warm taupe textured woven fabric, soft rounded arms", design_priority=5),
    _product("rug-1", "Modern Rug", "rug", 150, "cream", "120 x 170 cm", ("modern", "warm_modern", "minimalist")),
    _product("rug-2", "Natural Woven Rug", "rug", 320, "beige", "160 x 230 cm", ("warm_modern", "rustic", "scandinavian"), material="beige natural woven texture", design_priority=3),
    _product("rug-3", "Sand and Taupe Textured Rug", "rug", 340, "taupe", "160 x 230 cm", ("warm_modern", "modern"), material="subtle sand and taupe tonal pattern, tactile woven texture", design_priority=5),
    _product("table-1", "Oak Coffee Table", "table", 350, "natural wood", "90 x 50 x 42 cm", ("modern", "warm_modern", "scandinavian"), "rectangular"),
    _product("table-2", "Round Rustic Table", "table", 480, "brown", "diameter 75 x height 45 cm", ("rustic", "warm_modern"), "round", "brown timber", 2),
    _product("table-3", "Rounded Oak Coffee Table", "table", 390, "natural wood", "diameter 70 x height 42 cm", ("modern", "warm_modern", "scandinavian"), "round", "warm oak, sculptural rounded silhouette", 5),
    _product("lamp-1", "Warm Floor Lamp", "lamp", 220, "cream", "height 150 cm", ("modern", "warm_modern", "scandinavian"), material="soft fabric shade, warm ambient light", design_priority=3),
    _product("lamp-2", "Minimal Black Lamp", "lamp", 280, "black", "height 155 cm", ("modern", "minimalist")),
    _product("lamp-3", "Brass and Linen Floor Lamp", "lamp", 320, "brass", "height 145 cm", ("modern", "warm_modern"), material="brushed brass stem, warm linen shade", design_priority=5),
    _product("curtain-1", "Sheer Cream Curtains", "curtain", 180, "cream", "140 x 250 cm", ("modern", "warm_modern", "scandinavian")),
    _product("curtain-2", "Beige Linen Curtains", "curtain", 290, "beige", "140 x 260 cm", ("warm_modern", "rustic"), material="sand beige linen-look fabric", design_priority=4),
    _product("armchair-1", "Olive Accent Chair", "armchair", 520, "olive green", "75 x 78 x 82 cm", ("modern", "warm_modern"), material="muted olive woven fabric", design_priority=4),
    _product("armchair-2", "Scandinavian Chair", "armchair", 590, "cream", "72 x 76 x 80 cm", ("scandinavian", "warm_modern")),
    _product("shelf-1", "Oak Wall Shelf", "shelf", 130, "natural wood", "80 x 20 x 4 cm", ("modern", "warm_modern", "scandinavian"), material="natural oak", design_priority=3),
    _product("shelf-2", "Rustic Wall Shelf", "shelf", 190, "brown", "90 x 25 x 5 cm", ("rustic", "warm_modern")),
]

_ITEM_TYPE_ALIASES = {kind: kind for kind in SUPPORTED_TYPES}
_ITEM_TYPE_ALIASES.update({
    "ספה": "sofa", "ספות": "sofa", "שטיח": "rug", "שטיחים": "rug",
    "שולחן": "table", "שולחן קפה": "table", "שולחן סלון": "table", "שולחנות": "table", "coffee table": "table",
    "מנורה": "lamp", "מנורות": "lamp", "תאורה": "lamp", "מנורת עמידה": "lamp", "floor lamp": "lamp",
    "וילון": "curtain", "וילונות": "curtain", "curtains": "curtain",
    "כורסה": "armchair", "כורסאות": "armchair", "מדף": "shelf", "מדפים": "shelf",
})


def normalize_item_type(item_type: str) -> str | None:
    if not isinstance(item_type, str):
        return None
    return _ITEM_TYPE_ALIASES.get(item_type.strip().casefold())


def search_by_item_type(item_type: str) -> list[Product]:
    normalized = normalize_item_type(item_type)
    return [p for p in _PRODUCTS if p.item_type == normalized]
