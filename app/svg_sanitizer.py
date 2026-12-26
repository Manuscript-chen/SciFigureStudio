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
    "text", "tspan", "textpath", "defs", "lineargradient", "radialgradient", "stop", "clippath",
    "mask", "marker", "pattern", "use", "symbol", "title", "desc", "style",
    "filter", "fegaussianblur", "feoffset", "feflood", "fecomposite",
    "femerge", "femergenode", "fecolormatrix", "fedropshadow", "feblend",
}

FORBIDDEN_STYLE_PAT = re.compile(r"(expression\s*\(|javascript\s*:|@import\b|url\s*\(\s*['\"]?\s*(?:https?:|ftp:|file:|javascript:|data:text))", re.I)
_LINK_STRIP_ATTRS: Set[str] = {"href", "target", "rel", "download", "ping", "referrerpolicy"}
_SVG_NS = "http://www.w3.org/2000/svg"
_XLINK_HREF_KEY = "{http://www.w3.org/1999/xlink}href"
ET.register_namespace("", _SVG_NS)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
_EDITOR_NS_PAIRED_PAT = re.compile(
    r"<((?:metadata|rdf:rdf|sodipodi:[a-z0-9_.-]+|inkscape:[a-z0-9_.-]+))\b[^<>]*?(?<!/)>[\s\S]*?</\1\s*>",
    re.I,
)
_EDITOR_NS_SELF_PAT = re.compile(
    r"<(?:metadata|rdf:rdf|sodipodi:[a-z0-9_.-]+|inkscape:[a-z0-9_.-]+)\b[^<>]*?/>",
    re.I,
)
_EDITOR_NS_ATTR_PAT = re.compile(
    r"""\s+(?:inkscape|sodipodi|dc|cc|rdf|serif|sketch|xmlns:inkscape|xmlns:sodipodi|xmlns:dc|xmlns:cc|xmlns:rdf|xmlns:serif|xmlns:sketch)(?::[a-z0-9_.-]+)?\s*=\s*(?:"[^"]*"|'[^']*')""",
    re.I,
)


def strip_editor_ns_markup(markup: str) -> str:
    """Strip Inkscape/Sodipodi/RDF editor elements and undeclared inkscape:*/sodipodi:* attributes."""
    out = str(markup or "")
    for _ in range(3):
        nxt = _EDITOR_NS_PAIRED_PAT.sub("", out)
        nxt = _EDITOR_NS_SELF_PAT.sub("", nxt)
        if nxt == out:
            break
        out = nxt
    out = _EDITOR_NS_ATTR_PAT.sub("", out)
    return out


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[-1].lower()
    return tag.split(":", 1)[-1].lower()


def _check_and_unwrap_anchor(el: ET.Element) -> Tuple[bool, str]:
    """Validate <a> attributes against XSS/unsafe URIs, then unwrap <a> into a safe <g>."""
    for attr_key, attr_val in list(el.attrib.items()):
        akey = _local_name(attr_key)
        aval = str(attr_val or "").strip()
        if akey.startswith("on"):
            return False, f"forbidden event handler attribute {akey} in raw_svg"
        if akey in ("href", "xlink:href", "src"):
            low_v = aval.lower()
            if low_v.startswith(("javascript:", "vbscript:", "data:text/", "file:")):
                return False, f"forbidden unsafe URI in {akey}"
        if akey == "style" and FORBIDDEN_STYLE_PAT.search(aval):
            return False, "forbidden unsafe CSS expression/import in style attribute"
    el.tag = f"{{{_SVG_NS}}}g" if "}" in el.tag else "g"
    for attr_key in list(el.attrib.keys()):
        if _local_name(attr_key) in _LINK_STRIP_ATTRS:
            del el.attrib[attr_key]
    return True, ""


def _serialize_unwrapped_inner(root: ET.Element) -> str:
    """Serialize sanitized SVG ElementTree root without outer <svg> wrapper or unbound xlink prefixes."""
    for el in root.iter():
        if _XLINK_HREF_KEY in el.attrib:
            val = el.attrib.pop(_XLINK_HREF_KEY)
            if "href" not in el.attrib:
                el.attrib["href"] = val
    serialized = ET.tostring(root, encoding="unicode")
    if re.match(r"^<svg\b[^>]*/>$", serialized.strip(), flags=re.I):
        return ""
    inner = re.sub(r"^<svg[^>]*>", "", serialized, count=1, flags=re.I)
    inner = re.sub(r"</svg>\s*$", "", inner, count=1, flags=re.I)
    return inner.strip()


def sanitize_svg_markup(markup: str, *, allow_image: bool = False) -> Tuple[bool, str]:
    """Validate and clean raw SVG markup against XSS, script/event attributes, and raster pasting."""
    cleaned = str(markup or "").strip()
    if not cleaned:
        return False, "svg_markup is empty"

    cleaned = re.sub(r"^<\?xml[^>]*\?>\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"^<!DOCTYPE[^>]*>\s*", "", cleaned, flags=re.I)
    # Strip Inkscape/Sodipodi/RDF editor metadata blocks & undeclared inkscape:*/sodipodi:* attributes
    cleaned = strip_editor_ns_markup(cleaned)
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
        if "unbound prefix" in str(exc).lower():
            # Strip remaining unknown namespace prefixes (except xlink/xml) often left in Bioicons/Inkscape SVGs
            cleaned = re.sub(r"""\s+(?!xlink:|xml:)[a-z][a-z0-9_.-]*:[a-z0-9_.-]+\s*=\s*(?:"[^"]*"|'[^']*')""", "", cleaned, flags=re.I)
            wrapped = (
                f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">{cleaned}</svg>'
                if not cleaned.lower().startswith("<svg")
                else cleaned
            )
            try:
                root = ET.fromstring(wrapped)
            except ET.ParseError as exc2:
                return False, f"Invalid SVG XML syntax: {exc2}"
        else:
            return False, f"Invalid SVG XML syntax: {exc}"

    allowed = ALLOWED_SVG_TAGS | ({"image"} if allow_image else set())
    unwrapped_a = False
    for el in root.iter():
        lname = _local_name(el.tag)
        if lname == "a":
            ok_a, err_a = _check_and_unwrap_anchor(el)
            if not ok_a:
                return False, err_a
            unwrapped_a = True
            continue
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

    if unwrapped_a:
        return True, _serialize_unwrapped_inner(root)

    cleaned_inner = re.sub(r"^(?:<!--[\s\S]*?-->\s*)+", "", cleaned)
    if cleaned_inner.lower().startswith("<svg"):
        cleaned_inner = re.sub(r"^<svg[^>]*>", "", cleaned_inner, count=1, flags=re.I)
        cleaned_inner = re.sub(r"</svg>\s*$", "", cleaned_inner, count=1, flags=re.I)
    return True, cleaned_inner.strip()


def sanitize_raw_svg(markup: str) -> Tuple[bool, str]:
    """Validate and sanitize raw vector SVG markup (forbids embedded <image>)."""
    return sanitize_svg_markup(markup, allow_image=False)


def _strip_ns_attrs(el: ET.Element) -> None:
    if "}" in el.tag:
        el.tag = el.tag.rsplit("}", 1)[-1]
    clean_attrib = {}
    lname = _local_name(el.tag)
    for k, v in list(el.attrib.items()):
        akey = _local_name(k)
        aval = str(v or "").strip()
        if akey.startswith("on"):
            continue
        if akey in ("href", "src"):
            low = aval.lower()
            if low.startswith(("javascript:", "vbscript:", "data:text/", "file:", "http:", "https:", "//")):
                continue
            if lname != "image" and low and not low.startswith("#"):
                continue
            if lname == "image" and low and not (low.startswith("data:image/") or low.startswith("#")):
                continue
            clean_attrib["href"] = aval
            continue
        if akey == "style" and FORBIDDEN_STYLE_PAT.search(aval):
            continue
        out_key = k.rsplit("}", 1)[-1] if "}" in k else k
        clean_attrib[out_key] = v
    el.attrib.clear()
    el.attrib.update(clean_attrib)


def _prune_element(parent: ET.Element, allowed: Set[str]) -> None:
    for child in list(parent):
        lname = _local_name(child.tag)
        if lname == "a":
            child.tag = "g"
            for attr_key in list(child.attrib.keys()):
                if _local_name(attr_key) in _LINK_STRIP_ATTRS:
                    del child.attrib[attr_key]
            _strip_ns_attrs(child)
            _prune_element(child, allowed)
            continue
        if lname not in allowed:
            parent.remove(child)
            continue
        if lname == "style" and child.text and FORBIDDEN_STYLE_PAT.search(child.text):
            parent.remove(child)
            continue
        _strip_ns_attrs(child)
        _prune_element(child, allowed)


def sanitize_loaded_svg_fragment(markup: str) -> str:
    """Defensively strip forbidden tags/events/external URIs from loaded project SVG fragments."""
    raw = str(markup or "").strip()
    if not raw:
        return ""
    raw = re.sub(r"^<\?xml[^>]*\?>\s*", "", raw, flags=re.I)
    raw = re.sub(r"<!DOCTYPE[^>]*>", "", raw, flags=re.I)
    raw = re.sub(r"<!ENTITY[^>]*>", "", raw, flags=re.I)
    raw = strip_editor_ns_markup(raw)
    wrapped = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">{raw}</svg>'
    try:
        root = ET.fromstring(wrapped)
    except ET.ParseError:
        safe = re.sub(r"<\s*(?:script|foreignObject|iframe|object|embed)\b[^>]*>[\s\S]*?<\s*/\s*(?:script|foreignObject|iframe|object|embed)\s*>", "", raw, flags=re.I)
        safe = re.sub(r"\son[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", "", safe, flags=re.I)
        safe = re.sub(r"\b(?:xlink:)?href\s*=\s*(?:\"javascript:[^\"]*\"|'javascript:[^']*')", "", safe, flags=re.I)
        return safe.strip()
    allowed = ALLOWED_SVG_TAGS | {"image"}
    _prune_element(root, allowed)
    parts = [ET.tostring(ch, encoding="unicode") for ch in list(root)]
    return "".join(parts).strip()
