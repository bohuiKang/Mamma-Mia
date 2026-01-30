from __future__ import annotations

import re

# canonical vocab
COLOR_SET = {"red","black","white","blue","green","yellow","gray","brown","pink","purple","orange"}
TYPE_SET  = {"hoodie","coat","jacket","shirt","pants","jeans","shorts","skirt"}
ITEM_SET  = {"bag","backpack","hat","umbrella","phone"}
AGE_SET   = {"child","adult","elder"}

# simple synonym maps (extend as needed)
COLOR_SYNONYM = {
    "grey": "gray",
}
TYPE_SYNONYM = {
    "tshirt": "shirt",
    "t-shirt": "shirt",
    "tee": "shirt",
    "hooded": "hoodie",
    "trousers": "pants",
    "slacks": "pants",
    "denim": "jeans",
}
ITEM_SYNONYM = {
    "cellphone": "phone",
    "mobile": "phone",
    "cap": "hat",
}
AGE_SYNONYM = {
    "kid": "child",
    "kids": "child",
    "elderly": "elder",
    "old": "elder",
}

_WORD = re.compile(r"[^a-z]+")

def _norm_token(x: str) -> str:
    x = (x or "").strip().lower()
    x = x.replace("_", " ").replace("-", " ")
    x = _WORD.sub(" ", x).strip()
    x = x.replace(" ", "")
    return x

def normalize_value(key: str, value: str) -> str:
    v = _norm_token(value)
    if not v:
        return ""

    # key-specific normalization
    if key.endswith(".color"):
        v = COLOR_SYNONYM.get(v, v)
        return v if v in COLOR_SET else ""

    if key.endswith(".type"):
        v = TYPE_SYNONYM.get(v, v)
        return v if v in TYPE_SET else ""

    if key == "item":
        v = ITEM_SYNONYM.get(v, v)
        return v if v in ITEM_SET else ""

    if key == "age_hint":
        v = AGE_SYNONYM.get(v, v)
        return v if v in AGE_SET else ""

    return ""
