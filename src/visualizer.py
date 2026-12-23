"""יצירת הדמיה של חדר באמצעות FLUX ב-Cloudflare Workers AI."""
import base64
import io
import os
import re
from urllib.parse import urlsplit
from pathlib import Path

import httpx
from dotenv import load_dotenv
from PIL import Image, ImageOps


MODEL_IMAGE = "@cf/black-forest-labs/flux-2-klein-4b"
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"


class VisualizationError(Exception):
    """שגיאה שניתן להציג למשתמשת בלי לחשוף מפתחות."""


def prepare_room_image(image_path):
    """שומר עותק קטן של התמונה בזיכרון השיחה, בלי לשנות את המקור."""
    path = Path(image_path)
    if path.stat().st_size > 5 * 1024 * 1024:
        raise ValueError("Image exceeds 5 MB")
    with Image.open(path) as source:
        if source.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValueError("Unsupported image format")
        room = ImageOps.exif_transpose(source).convert("RGB")
        room.thumbnail((511, 511))
        buffer = io.BytesIO()
        room.save(buffer, format="JPEG", quality=90)
    return buffer.getvalue()


def is_product_thumbnail(url):
    """Only allow Google Shopping thumbnail hosts; never fetch arbitrary model URLs."""
    if not isinstance(url, str) or len(url) > 4096:
        return False
    try:
        parsed = urlsplit(url)
        return (parsed.scheme == "https" and not parsed.username and not parsed.password
                and parsed.port in (None, 443) and parsed.path == "/shopping"
                and bool(re.fullmatch(r"encrypted-tbn[0-9]+\.gstatic\.com", parsed.hostname or "")))
    except ValueError:
        return False


def _fetch_product_image(url):
    if not is_product_thumbnail(url):
        raise VisualizationError("לא ניתן לטעון תמונת מוצר ממקור זה.")
    try:
        with httpx.Client(timeout=12.0, follow_redirects=False) as client:
            with client.stream("GET", url) as response:
                response.raise_for_status()
                data = bytearray()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data) > 5 * 1024 * 1024:
                        raise ValueError("Image exceeds size limit")
        with Image.open(io.BytesIO(data)) as source:
            if source.width * source.height > 30_000_000 or source.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("Unsupported reference image")
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((511, 511))
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=90)
            return buffer.getvalue()
    except (httpx.HTTPError, ValueError, OSError, Image.DecompressionBombError) as error:
        raise VisualizationError("לא ניתן לטעון את אחת מתמונות המוצרים; ההצעות נשארו זמינות ללא הדמיה חדשה.") from error


def generate_room_design(room_bytes, prompt, products=None):
    """קריאה אחת למודל התמונות. מחזיר תמונת PIL להצגה ב-Gradio."""
    load_dotenv(ENV_PATH, override=True)
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not token:
        raise VisualizationError("חסרות הגדרות Cloudflare בקובץ .env המקומי.")
    if not room_bytes:
        raise VisualizationError("יש להעלות תמונה ולשלוח אותה בצ׳אט תחילה.")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 6000:
        raise VisualizationError("הוראות ההדמיה אינן תקינות.")
    prompt = (
        "Edit this exact room photograph. Preserve camera angle, wall geometry, floor, ceiling, "
        "doors, windows, fixed kitchen appliances and circulation. Make the requested design changes visible. "
        "Keep furniture explicitly requested to remain. Do not add duplicate furniture or block doors or paths. "
        "Create a polished photorealistic interior design, cohesive and believable, not a generic showroom. "
        "Honor specified upholstery colors and materials: warm taupe is not white. Use realistic textures, subtle tonal contrasts, and natural lighting. "
        "A coffee table is a low table in front of the sofa, never a dining table. Do not recolor or replace unselected furniture. "
        "No text or watermarks. Design instructions: " + prompt.strip()
    )
    # Choose landscape, portrait or square according to the reference photo.
    with Image.open(io.BytesIO(room_bytes)) as room:
        w, h = room.size
    if w / h > 1.15:
        width, height = 1024, 768
    elif h / w > 1.15:
        width, height = 768, 1024
    else:
        width = height = 1024
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{MODEL_IMAGE}"
    products = products or []
    if len(products) > 3:
        raise VisualizationError("הניסוי תומך בעד שלושה מוצרי ייחוס בהדמיה אחת.")
    files = {
        "input_image_0": ("room.jpg", room_bytes, "image/jpeg"),
        "width": (None, str(width)), "height": (None, str(height)),
    }
    labels = {"sofa": "sofa", "rug": "rug", "table": "low coffee table or table set",
              "lamp": "floor lamp", "curtain": "curtains", "armchair": "armchair", "shelf": "wall shelf", "ceiling_lamp":"ceiling light", "desk_lamp":"desk or table lamp", "plant":"potted plant", "bed":"bed", "wall_art":"wall art", "mirror":"mirror", "chair":"chair", "dining_table":"dining table", "cushion":"decorative cushion", "accessory":"decorative accessory"}
    if products:
        directions = []
        for index, product in enumerate(products, 1):
            kind = product.get("item_type")
            if product.get("demo") is not False or kind not in labels:
                raise VisualizationError("נתוני מוצר הייחוס אינם תקינים.")
            files[f"input_image_{index}"] = (f"product_{index}.jpg", _fetch_product_image(product.get("image_url")), "image/jpeg")
            directions.append(f"Image {index}: selected {labels[kind]} product; use this reference for its visible appearance.")
            print("Product reference loaded:", kind)
        prompt += ("\nREFERENCE PRIORITY: Image 0 is the room to edit. " + " ".join(directions)
                   + " Match the actual reference images over any conflicting text descriptions. Use one purchased unit per selected offer, "
                   "including only the components of a set shown in its reference. No duplicated floor lamps or extra items. "
                   "Preserve all unselected furnishings and architecture. Use natural scale; do not invent dimensions.")
    files["prompt"] = (None, prompt)
    print("FLUX reference images:", 1 + len(products))
    try:
        response = httpx.post(
            url,
            headers={"Authorization": f"Bearer {token}"},
            files=files,
            timeout=120.0,
        )
        print("FLUX status:", response.status_code)
        if response.status_code == 429:
            raise VisualizationError("מכסת השימוש או מגבלת הקצב של Cloudflare נוצלה. נסי מאוחר יותר.")
        if response.status_code in (401, 403):
            raise VisualizationError("החיבור ל-Cloudflare נדחה. בדקי את המפתח וההרשאות.")
        response.raise_for_status()
        payload = response.json()
        if not payload.get("success", True):
            raise VisualizationError("Cloudflare לא הצליח ליצור הדמיה.")
        data = base64.b64decode(payload["result"]["image"], validate=True)
        with Image.open(io.BytesIO(data)) as generated:
            return generated.convert("RGB")
    except httpx.TimeoutException as error:
        raise VisualizationError("יצירת ההדמיה ארכה יותר מדי. אפשר לנסות שוב.") from error
    except (httpx.HTTPError, KeyError, TypeError, ValueError, OSError) as error:
        raise VisualizationError("לא הצלחנו ליצור הדמיה. נסי שוב או בדקי את מכסת השימוש.") from error
