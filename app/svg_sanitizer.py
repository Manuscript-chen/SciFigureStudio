"""Strict AST/XML whitelist sanitizer for raw SVG fragments and imported vector assets.

Blocks inline event handlers (onload/onclick/onmouseover), <script>, <foreignObject>,
<iframe>/<object>/<embed>, SMIL event injection (<set>/<animate>), and javascript:/data:text/html URIs.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Set, Tuple

ALLOWED_SVG_TAGS: Set[str] = {
    "svg", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
    "text", "tspan", "defs", "lineargradient", "radialgradient", "stop", "clippath",
    "mask", "marker", "pattern", "use", "symbol", "title", "desc", "style",
    "filter", "fegaussianblur", "feoffset", "feflood", "fecomposite",
    "femerge", "femergenode", "fecolormatrix", "fedropshadow", "feblend",
}

FORBIDDEN_STYLE_PAT = re.compile(r"(expression\s*\(|javascript\s*:|@import\b|url\s*\(\s*['\"]?\s*(?:https?:|ftp:|file:|javascript:|data:text))", re.I)


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[-1].lower()
    return tag.split(":", 1)[-1].lower()


def sanitize_svg_markup(markup: str, *, allow_image: bool = False) -> Tuple[bool, str]:
    """Validate and clean raw SVG markup against XSS, script/event attributes, and raster pasting."""
    cleaned = str(markup or "").strip()
    if not cleaned:
        return False, "svg_markup is empty"

    cleaned = re.sub(r"^<\?xml[^>]*\?>\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"^<!DOCTYPE[^>]*>\s*", "", cleaned, flags=re.I)
    if "<!ENTITY" in cleaned.upper() or "<!DOCTYPE" in cleaned.upper():
        return False, "XML entities and DOCTYPE are forbidden in SVG markup"

    wrapped = (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">{cleaned}</svg>'
        if not cleaned.lower().startswith("<svg")
        else cleaned
    )
    try:
        root = ET.fromstring(wrapped)
    except ET.ParseError as exc:
        return False, f"Invalid SVG XML syntax: {exc}"

    allowed = ALLOWED_SVG_TAGS | ({"image"} if allow_image else set())
    for el in root.iter():
        lname = _local_name(el.tag)
        if lname == "image" and not allow_image:
            return False, "embedded <image> inside add_raw_svg is forbidden (use pure vectors)"
        if lname not in allowed:
            return False, f"forbidden SVG element <{lname}> in raw_svg"

        for attr_key, attr_val in list(el.attrib.items()):
            akey = _local_name(attr_key)
            aval = str(attr_val or "").strip()
            if akey.startswith("on"):
                return False, f"forbidden event handler attribute {akey} in raw_svg"
            if akey in ("href", "xlink:href", "src"):
                low_v = aval.lower()
                if low_v.startswith(("javascript:", "vbscript:", "data:text/", "file:")):
                    return False, f"forbidden unsafe URI in {akey}"
                if lname != "image" and not (low_v.startswith("#") or low_v == ""):
                    return False, f"external reference in <{lname} {akey}> is forbidden"
            if akey == "style" and FORBIDDEN_STYLE_PAT.search(aval):
                return False, "forbidden unsafe CSS expression/import in style attribute"
        if lname == "style" and el.text and FORBIDDEN_STYLE_PAT.search(el.text):
            return False, "forbidden unsafe CSS rule in <style> tag"

    cleaned_inner = re.sub(r"^(?:<!--[\s\S]*?-->\s*)+", "", cleaned)
    if cleaned_inner.lower().startswith("<svg"):
        cleaned_inner = re.sub(r"^<svg[^>]*>", "", cleaned_inner, count=1, flags=re.I)
        cleaned_inner = re.sub(r"</svg>\s*$", "", cleaned_inner, count=1, flags=re.I)
    return True, cleaned_inner.strip()
