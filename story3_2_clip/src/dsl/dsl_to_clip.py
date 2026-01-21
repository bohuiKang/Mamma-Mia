# src/dsl/dsl_to_clip.py
from __future__ import annotations

from typing import Dict, List, Tuple

# 예시 DSL 형식 가정:
# {
#   "must": [{"attr":"upper_color","value":"red"}, {"attr":"has_item","value":"backpack"}],
#   "should": [...],
#   "neg": [...]
# }

_ATTR_TO_PHRASE = {
    "upper_color": lambda v: f"wearing a {v} top",
    "lower_color": lambda v: f"wearing {v} pants",
    "has_item": lambda v: f"with a {v}",
    "gender": lambda v: f"{v} person",
    "age_hint": lambda v: f"{v} person",
}

# 최소한의 사전 정규화(이미 qwen_parser normalize_value가 있다면 여기선 얇게)
_VALUE_MAP = {
    "navy": "blue",
    "grey": "gray",
    "bag": "backpack",
}

def _norm(v: str) -> str:
    v = (v or "").strip().lower()
    return _VALUE_MAP.get(v, v)

def dsl_to_clip_text(dsl: Dict) -> str:
    must = dsl.get("must", [])[:2]  # 이미 must 2개 제한이지만 안전하게
    parts: List[str] = ["a person"]  # CLIP 베이스 문장
    for clause in must:
        attr = clause.get("attr")
        val = _norm(clause.get("value", ""))
        fn = _ATTR_TO_PHRASE.get(attr)
        if fn and val:
            parts.append(fn(val))
    # CLIP은 짧은 게 유리한 편: 콤마로 나열
    return ", ".join(parts)

def make_text_candidates(dsl: Dict) -> List[str]:
    # 데모용: 1) 단일 프롬프트 2) 속성별로 분해한 프롬프트도 함께 점수 확인
    main = dsl_to_clip_text(dsl)
    must = dsl.get("must", [])[:2]
    atomic = []
    for clause in must:
        attr = clause.get("attr")
        val = _norm(clause.get("value", ""))
        fn = _ATTR_TO_PHRASE.get(attr)
        if fn and val:
            atomic.append(", ".join(["a person", fn(val)]))
    # 중복 제거(순서 유지)
    out = []
    for t in [main] + atomic:
        if t and t not in out:
            out.append(t)
    return out

def make_text_candidates_v1(obj: dict) -> list[str]:
    """
    story3_1_parser v1 schema:
      obj["clauses"] = [{"type": "must|should", "key": str, "value": str, ...}, ...]
    """
    clauses = obj.get("clauses") or []
    must = [c for c in clauses if isinstance(c, dict) and c.get("type") == "must"][:2]
    should = [c for c in clauses if isinstance(c, dict) and c.get("type") == "should"][:1]
    picked = must + should

    KEY_TO_ATTR = {
        "top.color": "upper_color",
        "bottom.color": "lower_color",
        "item": "has_item",
        "age_hint": "age_hint",

        "top.type": "has_item",
        "bottom.type": "has_item",
    }

    dsl = {"must": []}
    for c in picked:
        key = str(c.get("key", "")).strip()
        val = str(c.get("value", "")).strip()
        attr = KEY_TO_ATTR.get(key)
        if attr and val:
            dsl["must"].append({"attr": attr, "value": val})

    return make_text_candidates(dsl)
