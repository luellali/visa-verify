"""Convert Docling text provenance to normalized top-left page coordinates."""

import math
from typing import Any


def evidence_blocks(document: dict[str, Any]) -> list[dict[str, Any]]:
    content = document.get("json_content") or {}
    pages = content.get("pages") or {}
    result = []
    for item in content.get("texts") or []:
        text = item.get("text")
        reference = item.get("self_ref")
        if (
            not isinstance(text, str)
            or not text.strip()
            or not isinstance(reference, str)
        ):
            continue
        for index, provenance in enumerate(item.get("prov") or []):
            try:
                number = int(provenance["page_no"])
                size = pages[str(number)]["size"]
                width, height = float(size["width"]), float(size["height"])
                box = provenance["bbox"]
                left, top, right, bottom = (float(box[k]) for k in ("l", "t", "r", "b"))
                if not all(
                    math.isfinite(v) for v in (width, height, left, top, right, bottom)
                ):
                    continue
                if width <= 0 or height <= 0 or number <= 0:
                    continue
                if box.get("coord_origin") == "BOTTOMLEFT":
                    top, bottom = height - top, height - bottom
                elif box.get("coord_origin") != "TOPLEFT":
                    continue
                if not (0 <= left < right <= width and 0 <= top < bottom <= height):
                    continue
                result.append(
                    {
                        "id": f"{reference}:{index}",
                        "text": text,
                        "page": number,
                        "rect": {
                            "x": left / width,
                            "y": top / height,
                            "width": (right - left) / width,
                            "height": (bottom - top) / height,
                        },
                    }
                )
            except KeyError, TypeError, ValueError, OverflowError:
                continue
    return result
