"""
tagger.py - tags a rubbish photo with Google Gemini.

Other modules only need two functions:
    tag_photo(path)        -> for a photo saved on disk
    tag_image_bytes(data)  -> for a photo downloaded from WhatsApp/Twilio

Both return a plain dict, ready to save in the database:
    {"label": "illegal_dumping", "confidence": 0.87,
     "reason": "Pile of plastic bags on a grass slope",
     "size": "large", "standing_water": False,
     "needs_review": False, "model": "gemini-3.8-flash"}

If tagging fails (no internet, bad key, unreadable photo) the label is "error"
and the reason explains why. The bot should then still save the report and let
the JMB/MC set the label by hand.
"""

import io
import os
import time
from enum import Enum
from pathlib import Path

from dotenv import load_dotenv
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

# iPhone photos are HEIC. This lets Pillow open them.
import pillow_heif

pillow_heif.register_heif_opener()

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")

# Change the model here (or in .env) without touching anything else.
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# Below this confidence the dashboard should ask the JMB/MC to check the label.
REVIEW_THRESHOLD = 0.6

# Photos are shrunk to this size before sending: cheaper and faster,
# and still enough detail to see rubbish.
MAX_SIDE_PX = 1024


class Label(str, Enum):
    illegal_dumping = "illegal_dumping"
    bulky_waste = "bulky_waste"
    overflowing_bin = "overflowing_bin"
    littering = "littering"
    drain_blockage = "drain_blockage"
    not_rubbish = "not_rubbish"


LABELS = [label.value for label in Label]


class Size(str, Enum):
    none = "none"
    small = "small"
    medium = "medium"
    large = "large"


class TagResult(BaseModel):
    label: Label
    confidence: float = Field(description="0.0 to 1.0, how sure you are of the label")
    reason: str = Field(description="One short sentence describing what you see")
    size: Size = Field(description="How much rubbish: none, small, medium or large")
    standing_water: bool = Field(description="True if standing water is visible in or near the rubbish")


# The rules below are also the rules for labelling the test photos by hand.
# If you change one, change the other (see README).
PROMPT = """You check photos that residents of a Malaysian flat estate send to report rubbish problems.
Choose exactly one label.

Labels:
- drain_blockage: rubbish inside, or blocking, a drain, gutter, monsoon drain or river channel.
- bulky_waste: large discarded items such as furniture, mattresses, appliances, cabinets or big boards.
- overflowing_bin: a rubbish bin that is full, or rubbish piled or spilling around a bin or bin area.
- illegal_dumping: a pile or heap of rubbish or bags left where it does not belong, away from any bin.
- littering: small items scattered around (wrappers, bottles, cups, paper), not in a pile.
- not_rubbish: no rubbish problem worth reporting, or the photo is not about rubbish at all.

If more than one label fits, use the FIRST one in this order:
drain_blockage, bulky_waste, overflowing_bin, illegal_dumping, littering, not_rubbish.

Also report:
- size: none (no rubbish), small (a few items, fits in one bag), medium (several bags or one large item),
  large (a heap, many bags, or several large items).
- standing_water: true only if you can see standing water in or near the rubbish
  (puddles, water in containers, tyres or a blocked drain). Mosquitoes breed in it.

Describe only the rubbish and the place. Never describe or identify people, faces or vehicle plates.
"""


def _prepare_image(data: bytes) -> bytes:
    """Open any photo (JPEG, PNG, HEIC), fix rotation, shrink it, return JPEG bytes."""
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85)
    return out.getvalue()


def _error(reason: str) -> dict:
    return {"label": "error", "confidence": 0.0, "reason": reason,
            "size": "none", "standing_water": False, "needs_review": True, "model": MODEL}


_client = None


def _get_client():
    """Create the Gemini client once, the first time it is needed."""
    global _client
    if _client is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            hint = ""
            if (HERE / ".env.txt").exists():
                hint = " Found '.env.txt': rename it to '.env' (Windows hid the .txt)."
            raise RuntimeError(f"GEMINI_API_KEY not found. Put your .env file in {HERE}.{hint}")
        from google import genai  # imported here so the rest works without the SDK

        _client = genai.Client(api_key=key)
    return _client


def tag_image_bytes(data: bytes, retries: int = 3) -> dict:
    """Tag a photo given as raw bytes. Never raises: returns label 'error' instead."""
    from google.genai import types

    try:
        jpeg = _prepare_image(data)
    except Exception as e:
        return _error(f"Could not open image: {e}")

    try:
        client = _get_client()
    except Exception as e:
        return _error(str(e))

    last_error = ""
    for attempt in range(1, retries + 1):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=[types.Part.from_bytes(data=jpeg, mime_type="image/jpeg"), PROMPT],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=TagResult,
                    temperature=0,  # same photo -> same answer, as far as possible
                ),
            )
            result = response.parsed
            if result is None:
                result = TagResult.model_validate_json(response.text)
            confidence = max(0.0, min(1.0, float(result.confidence)))
            return {
                "label": result.label.value,
                "confidence": round(confidence, 2),
                "reason": result.reason.strip(),
                "size": result.size.value,
                "standing_water": bool(result.standing_water),
                "needs_review": confidence < REVIEW_THRESHOLD,
                "model": MODEL,
            }
        except Exception as e:
            last_error = str(e)
            # 429 = too many requests on the free tier; 503 = Google's servers are busy.
            # Both usually clear up after a short wait, so wait longer each try.
            busy = any(code in last_error for code in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE"))
            wait = 30 * attempt if busy else 5
            if attempt < retries:
                time.sleep(wait)

    return _error(f"Gemini failed after {retries} tries: {last_error[:200]}")


def tag_photo(path) -> dict:
    """Tag a photo saved on disk."""
    try:
        data = Path(path).read_bytes()
    except OSError as e:
        return _error(f"Could not read file: {e}")
    return tag_image_bytes(data)


if __name__ == "__main__":
    # Quick check from the command line:  python tagger.py path\to\photo.jpg
    import json
    import sys

    if len(sys.argv) != 2:
        print("Usage: python tagger.py <photo>")
        sys.exit(1)
    print(json.dumps(tag_photo(sys.argv[1]), indent=2))
