"""Instant (<20ms) deterministic local intent fast-path for common direct canvas chat commands.

Handles unambiguous short user requests (overlap fix, align, halo, punct, delete, z-order,
quick recolor/font-size/bold/italic on selected items) directly via SceneStore.apply_ops
so routine edits complete in 0.02s instead of waiting on an LLM roundtrip.
Complex, ambiguous, Q&A, or multi-step requests ALWAYS fall through to the warm Antigravity AI.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from math_renderer import run_fast_local_fix

_COLOR_WORDS = [
    ("墨蓝", "#1F3C63"), ("深蓝", "#1E3A5F"), ("藏蓝", "#1E3A5F"), ("海蓝", "#264E78"),
    ("蓝", "#2563EB"), ("松青", "#2D7268"), ("青绿", "#0F766E"), ("青", "#0F766E"),
    ("深绿", "#166534"), ("绿", "#2D7268"), ("暖陶", "#B85D3B"), ("砖红", "#B85D3B"),
    ("暗红", "#B91C1C"), ("红", "#DC2626"), ("橙", "#D97706"), ("赭金", "#B87A38"),
    ("黄", "#CA8A04"), ("紫", "#4F46E5"), ("深灰", "#334155"), ("浅灰", "#E2E8F0"),
    ("灰", "#64748B"), ("黑", "#111827"), ("深墨", "#1C2026"), ("白", "#FFFFFF"),
]

_QUESTION_RE = re.compile(r"[？?]|为什么|怎么|如何|建议|推荐|评价|分析|解释|帮我看|帮我画|重画|重构|参考|风格|配色方案")


def _extract_hex(text: str) -> str:
    m = re.search(r"#[0-9a-fA-F]{6}\b", text)
    if m:
        return m.group(0).upper()
    for zh, hx in _COLOR_WORDS:
        if zh in text:
            return hx
    return ""


def try_instant_local_command(
    store: Any,
    fig_id: str,
    instruction: str,
    selected_ids: List[str],
    *,
    ref_image_path: str = "",
    client_bboxes: Optional[Dict[str, Dict[str, Any]]] = None,
    client_overlaps: Optional[List[Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Return fast local result dict if instruction is an unambiguous instant canvas edit; else None."""
    if ref_image_path:
        return None
    raw = str(instruction or "").strip()
    if not raw or len(raw) > 42 or "\n" in raw or _QUESTION_RE.search(raw):
        return None
    # Never hijack compound multi-action sentences with multiple clauses
    if len(re.findall(r"[，,；;。]", raw)) >= 2:
        return None

    # 1. Built-in instant whole-canvas cleanups
    if re.search(r"(散开|解决|消除|去除|修复).{0,6}重叠", raw):
        res = run_fast_local_fix(store, fig_id, "fix_overlap", selected_ids, client_bboxes=client_bboxes, client_overlaps=client_overlaps)
        return {"ok": bool(res.get("ok")), "changed": int(res.get("changed") or 0), "note": res.get("note", "一键散开重叠"), "reply": res.get("summary") or "已完成重叠检查。"}
    if re.search(r"(加|开启|添加).{0,4}(挡线)?白底", raw):
        res = run_fast_local_fix(store, fig_id, "fix_halo", selected_ids)
        return {"ok": bool(res.get("ok")), "changed": int(res.get("changed") or 0), "note": res.get("note", "一键加挡线白底"), "reply": res.get("summary") or "已处理跨线白底。"}
    if re.search(r"(修|统一|改).{0,4}(中文)?标点", raw):
        res = run_fast_local_fix(store, fig_id, "fix_punct", selected_ids)
        return {"ok": bool(res.get("ok")), "changed": int(res.get("changed") or 0), "note": res.get("note", "一键修中文标点"), "reply": res.get("summary") or "标点检查完成。"}

    # 2. Multi-selection alignment & distribution
    if len(selected_ids) >= 2:
        align_map = [
            (r"左对齐", "left", "左对齐"),
            (r"右对齐", "right", "右对齐"),
            (r"水平居中", "hcenter", "水平居中"),
            (r"顶对齐|上对齐", "top", "顶对齐"),
            (r"底对齐|下对齐", "bottom", "底对齐"),
            (r"垂直居中", "vcenter", "垂直居中"),
            (r"横向?等距|水平分布", "distribute_h", "横向等距分布"),
            (r"纵向?等距|垂直分布", "distribute_v", "纵向等距分布"),
        ]
        for pat, mode, lbl in align_map:
            if re.search(pat, raw):
                res = store.apply_ops(fig_id, [{"op": "align_distribute", "mode": mode, "ids": list(selected_ids)}], actor="ai", note=lbl)
                return {"ok": bool(res.get("ok")), "changed": len(selected_ids), "note": lbl, "reply": f"已对选中的 {len(selected_ids)} 项执行{lbl}。"}
        if re.fullmatch(r"(帮我)?(把选中的?)?(自动)?对齐一下?", raw):
            res = run_fast_local_fix(store, fig_id, "fix_align", selected_ids)
            return {"ok": bool(res.get("ok")), "changed": int(res.get("changed") or 0), "note": "一键对齐分布", "reply": res.get("summary") or "已对齐选中元素。"}

    # 3. Direct single/multi-selection edits (requires active selection)
    if not selected_ids:
        return None

    if re.fullmatch(r"(帮我)?(把)?(这个|这些|选中(的|元素)?)?(删除|删掉|移除)吧?", raw):
        ops = [{"op": "delete", "id": eid} for eid in selected_ids]
        res = store.apply_ops(fig_id, ops, actor="ai", note="删除选中元素")
        return {"ok": bool(res.get("ok")), "changed": len(ops), "note": "删除选中元素", "reply": f"已删除选中的 {len(ops)} 项元素。"}

    z_map = [(r"置顶|放到?最前面|最上层", "front", "置顶"), (r"置底|放到?最(后面|底层|下层)", "back", "置底"), (r"上移一层", "up", "上移一层"), (r"下移一层", "down", "下移一层")]
    for pat, mode, lbl in z_map:
        if re.search(pat, raw):
            ops = [{"op": "z_order", "id": eid, "mode": mode} for eid in selected_ids]
            res = store.apply_ops(fig_id, ops, actor="ai", note=lbl)
            return {"ok": bool(res.get("ok")), "changed": len(ops), "note": lbl, "reply": f"已将选中的 {len(ops)} 项{lbl}。"}

    # Direct text weight / font-size / recolor on selected elements
    insp = store.inspect_scene(fig_id)
    el_map = {e["id"]: e for e in (insp.get("elements") or [])}
    sel_els = [el_map[eid] for eid in selected_ids if eid in el_map and not el_map[eid].get("locked")]
    if not sel_els:
        return None

    if re.search(r"(加粗|粗体)", raw) and not re.search(r"取消|去掉", raw):
        ops = [{"op": "edit_text", "id": e["id"], "bold": True} for e in sel_els if e.get("kind") == "text"]
        if ops:
            res = store.apply_ops(fig_id, ops, actor="ai", note="文字加粗")
            return {"ok": bool(res.get("ok")), "changed": len(ops), "note": "文字加粗", "reply": f"已将 {len(ops)} 处选中文字设为加粗。"}
    if re.search(r"(去掉|取消).{0,2}(加粗|粗体)", raw):
        ops = [{"op": "edit_text", "id": e["id"], "bold": False} for e in sel_els if e.get("kind") == "text"]
        if ops:
            res = store.apply_ops(fig_id, ops, actor="ai", note="取消加粗")
            return {"ok": bool(res.get("ok")), "changed": len(ops), "note": "取消加粗", "reply": f"已取消 {len(ops)} 处选中文字加粗。"}
    if re.search(r"(字号|字体).{0,2}(加大|放大|调大|大一点)|放大文字", raw):
        ops = [{"op": "edit_text", "id": e["id"], "font_delta": 2} for e in sel_els if e.get("kind") == "text"]
        if ops:
            res = store.apply_ops(fig_id, ops, actor="ai", note="放大字号")
            return {"ok": bool(res.get("ok")), "changed": len(ops), "note": "放大字号", "reply": f"已将 {len(ops)} 处选中文字字号加大。"}
    if re.search(r"(字号|字体).{0,2}(缩小|调小|改小|小一点)|缩小文字", raw):
        ops = [{"op": "edit_text", "id": e["id"], "font_delta": -2} for e in sel_els if e.get("kind") == "text"]
        if ops:
            res = store.apply_ops(fig_id, ops, actor="ai", note="缩小字号")
            return {"ok": bool(res.get("ok")), "changed": len(ops), "note": "缩小字号", "reply": f"已将 {len(ops)} 处选中文字字号缩小。"}

    if re.search(r"(去掉?|清除|不要)(边框|描边)", raw):
        ops = [{"op": "restyle", "id": e["id"], "stroke_mode": "none"} for e in sel_els]
        res = store.apply_ops(fig_id, ops, actor="ai", note="去除描边")
        return {"ok": bool(res.get("ok")), "changed": len(ops), "note": "去除描边", "reply": f"已去除选中 {len(ops)} 项的描边边框。"}
    if re.search(r"(去掉?|清除|不要)填充|改为?透明底", raw):
        ops = [{"op": "restyle", "id": e["id"], "fill_mode": "none"} for e in sel_els]
        res = store.apply_ops(fig_id, ops, actor="ai", note="改为无填充")
        return {"ok": bool(res.get("ok")), "changed": len(ops), "note": "改为无填充", "reply": f"已将选中 {len(ops)} 项设为无填充透明底。"}

    if re.search(r"(改|换|变|调).{0,6}(色|#[0-9a-fA-F]{6})", raw) or re.fullmatch(r"(改成|换成|改为|变成)?[\u4e00-\u9fff]{1,3}色?", raw):
        hx = _extract_hex(raw)
        if hx:
            ops = []
            for e in sel_els:
                if e.get("kind") == "text":
                    ops.append({"op": "edit_text", "id": e["id"], "color": hx})
                elif "边框" in raw or "描边" in raw:
                    ops.append({"op": "restyle", "id": e["id"], "stroke": hx, "stroke_mode": "solid"})
                else:
                    ops.append({"op": "restyle", "id": e["id"], "fill": hx, "stroke": hx, "fill_mode": "solid"})
            res = store.apply_ops(fig_id, ops, actor="ai", note=f"一键改色 {hx}")
            return {"ok": bool(res.get("ok")), "changed": len(ops), "note": f"改色 {hx}", "reply": f"已将选中的 {len(ops)} 项颜色更新为 {hx}。"}

    return None
