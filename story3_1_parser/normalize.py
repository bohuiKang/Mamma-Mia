from __future__ import annotations

import re

COLOR_MAP = {
    "red": {"red", "붉", "빨강", "빨간", "적색"},
    "black": {"black", "검정", "검은", "흑색"},
    "white": {"white", "흰", "하얀", "백색"},
    "blue": {"blue", "파랑", "파란", "청색"},
    "green": {"green", "초록", "녹색"},
    "yellow": {"yellow", "노랑", "황색"},
    "gray": {"gray", "grey", "회색", "그레이"},
    "brown": {"brown", "갈색"},
    "pink": {"pink", "분홍", "핑크"},
    "purple": {"purple", "보라"},
    "orange": {"orange", "주황"}
}

TYPE_MAP = {
    "hoodie": {"hoodie", "후드", "후드티"},
    "coat": {"coat", "코트"},
    "jacket": {"jacket", "자켓", "재킷"},
    "shirt": {"shirt", "셔츠", "티셔츠", "티"},
    "pants": {"pants", "바지"},
    "jeans": {"jeans", "청바지", "데님"},
    "shorts": {"shorts", "반바지"},
    "skirt": {"skirt", "치마"}
}

ITEM_MAP = {
    "bag": {"bag", "가방"},
    "backpack": {"backpack", "백팩", "배낭"},
    "hat": {"hat", "모자", "캡", "cap"},
    "hood": {"hood", "후드"},
    "umbrella": {"umbrella", "우산"},
    "phone": {"phone", "휴대폰", "핸드폰"}
}

AGE_MAP = {
    "child": {"child", "kid", "어린이", "아이", "유아", "초등"},
    "adult": {"adult", "성인"},
    "elder": {"elder", "노인", "어르신", "고령"}
}

def _match_map(value: str, mapping: dict[str, set[str]]) -> str | None:
    v = value.strip().lower()
    for norm, aliases in mapping.items():
        for a in aliases:
            if a.lower() in v:
                return norm
    return None

def normalize_value(key: str, value: str) -> str:
    if not isinstance(value, str):
        return str(value)

    if key.endswith(".color"):
        m = _match_map(value, COLOR_MAP)
        return m or value.strip().lower()

    if key.endswith(".type"):
        m = _match_map(value, TYPE_MAP)
        return m or value.strip().lower()

    if key == "item":
        m = _match_map(value, ITEM_MAP)
        return m or value.strip().lower()

    if key == "age_hint":
        m = _match_map(value, AGE_MAP)
        return m or value.strip().lower()

    return re.sub(r"\s+", " ", value.strip().lower())
