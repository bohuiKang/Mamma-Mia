"""
dsl_parser_v1.py

Korean appearance description -> Fixed DSL(v1) -> Edge CCTV payload

Requires:
  pip install openai pydantic python-dotenv

Env:
  OPENAI_API_KEY=...
  OPENAI_BASE_URL=...   (optional; for gateway/proxy)
"""

from __future__ import annotations

import os
import json
import re
from enum import Enum
from typing import Dict, List, Literal, Optional, Sequence, Set, Tuple

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field, model_validator
from typing import Iterable, List, TypeVar

T = TypeVar("T")

def dedupe_preserve_order(items: Iterable[T]) -> List[T]:
    seen = set()
    out: List[T] = []
    for x in items:
        if x in seen:
            continue
        seen.add(x)
        out.append(x)
    return out

# ---------------------------------------------------------------------------
# 0. Config / Client
# ---------------------------------------------------------------------------

load_dotenv()

GMS_API_KEY = os.getenv("GMS_API_KEY")
GMS_API_URL = os.getenv("GMS_API_URL")

DEFAULT_MODEL = os.getenv("OPENAI_MODEL")  # gpt-4o


def _new_client() -> OpenAI:
    # base_url is optional; omit if not set.
    if GMS_API_URL:
        return OpenAI(api_key=GMS_API_KEY, base_url=GMS_API_URL)
    return OpenAI(api_key=GMS_API_KEY)


# ---------------------------------------------------------------------------
# 1. DSL Definition (v1 Fixed Contract)
# ---------------------------------------------------------------------------

class TargetEnum(str, Enum):
    PERSON = "person"


class OpEnum(str, Enum):
    EQ = "eq"
    CONTAINS = "contains"


class KeyEnum(str, Enum):
    AGE_HINT = "age_hint"
    TOP_COLOR = "top.color"
    TOP_TYPE = "top.type"
    BOTTOM_COLOR = "bottom.color"
    BOTTOM_TYPE = "bottom.type"
    ITEMS = "items"


# ---------------------------------------------------------------------------
# 2. Whitelists (v1 Fixed)
# ---------------------------------------------------------------------------

VALID_AGE: Set[str] = {"child", "adult", "unknown"}
VALID_COLORS: Set[str] = {"red", "blue", "black", "white", "gray", "green", "yellow"}
VALID_TOP: Set[str] = {"hoodie", "jacket", "coat", "tshirt", "shirt", "sweater"}
VALID_BOTTOM: Set[str] = {"jeans", "pants", "skirt", "shorts"}
VALID_ITEMS: Set[str] = {"backpack", "bag", "hat", "hood", "glasses"}

VALUE_WHITELIST: Dict[KeyEnum, Set[str]] = {
    KeyEnum.AGE_HINT: VALID_AGE,
    KeyEnum.TOP_COLOR: VALID_COLORS,
    KeyEnum.BOTTOM_COLOR: VALID_COLORS,
    KeyEnum.TOP_TYPE: VALID_TOP,
    KeyEnum.BOTTOM_TYPE: VALID_BOTTOM,
    KeyEnum.ITEMS: VALID_ITEMS,
}

MUST_TYPES: Set[str] = {"must", "should"}


# ---------------------------------------------------------------------------
# 3. Models
#    - Clause enforces key/op constraints
#    - SearchCommandLLM: only what we ask the model to output
#    - SearchCommandOut: what we send to edge (includes raw_text)
# ---------------------------------------------------------------------------

class Clause(BaseModel):
    type: Literal["must", "should"]
    key: KeyEnum
    op: OpEnum
    value: str

    @model_validator(mode="after")
    def enforce_key_op_rules(self):
        if self.key == KeyEnum.ITEMS and self.op != OpEnum.CONTAINS:
            raise ValueError("Spec Violation: items must use contains")
        if self.key == KeyEnum.AGE_HINT and self.op != OpEnum.EQ:
            raise ValueError("Spec Violation: age_hint must use eq")
        return self


class SearchCommandLLM(BaseModel):
    # LLM output schema: keep minimal to reduce omission risk
    schema_version: Literal["v1"] = "v1"
    target: TargetEnum = TargetEnum.PERSON
    clauses: List[Clause] = Field(default_factory=list)
    confidence: float = Field(0.6, ge=0.0, le=1.0)
    notes: Optional[List[str]] = None


class SearchCommandOut(BaseModel):
    schema_version: Literal["v1"] = "v1"
    raw_text: str
    target: TargetEnum = TargetEnum.PERSON
    clauses: List[Clause] = Field(default_factory=list)
    confidence: float = Field(0.0, ge=0.0, le=1.0)
    notes: Optional[List[str]] = None


# ---------------------------------------------------------------------------
# 4. Normalization (Korean/English synonyms -> exact whitelist values)
# ---------------------------------------------------------------------------

def _lower_clean(s: str) -> str:
    return re.sub(r"\s+", "", s.strip().lower())


COLOR_SYNONYMS: Dict[str, str] = {
    # black
    "black": "black", "검정": "black", "검은": "black", "흑": "black",
    # white
    "white": "white", "흰": "white", "흰색": "white", "하양": "white", "화이트": "white",
    # gray
    "gray": "gray", "grey": "gray", "회색": "gray", "그레이": "gray",
    # blue
    "blue": "blue", "파랑": "blue", "파란": "blue", "파란색": "blue", "블루": "blue",
    # red
    "red": "red", "빨강": "red", "빨간": "red", "빨간색": "red", "레드": "red",
    # green
    "green": "green", "초록": "green", "초록색": "green", "그린": "green",
    # yellow
    "yellow": "yellow", "노랑": "yellow", "노란": "yellow", "노란색": "yellow", "옐로": "yellow",
    # navy / 남색 등은 v1에 없음 -> 정책적으로 blue로 흡수
    "남색": "blue", "네이비": "blue", "곤색": "blue",
}

TOP_SYNONYMS: Dict[str, str] = {
    "hoodie": "hoodie", "후드": "hoodie", "후드티": "hoodie", "후드티셔츠": "hoodie",
    "jacket": "jacket", "자켓": "jacket", "재킷": "jacket", "점퍼": "jacket",
    "coat": "coat", "코트": "coat", "롱패딩": "coat", "패딩": "coat", "외투": "coat",
    "tshirt": "tshirt", "티": "tshirt", "티셔츠": "tshirt", "반팔": "tshirt",
    "shirt": "shirt", "셔츠": "shirt", "교복셔츠": "shirt", "와이셔츠": "shirt",
    "sweater": "sweater", "스웨터": "sweater", "니트": "sweater", "조끼": "sweater",
}

BOTTOM_SYNONYMS: Dict[str, str] = {
    "jeans": "jeans", "청바지": "jeans", "데님": "jeans",
    "pants": "pants", "바지": "pants", "슬랙스": "pants", "면바지": "pants", "카고": "pants", "카고팬츠": "pants",
    "skirt": "skirt", "치마": "skirt", "스커트": "skirt",
    "shorts": "shorts", "반바지": "shorts", "쇼츠": "shorts",
}

ITEM_SYNONYMS: Dict[str, str] = {
    "backpack": "backpack", "책가방": "backpack", "백팩": "backpack",
    "bag": "bag", "가방": "bag", "숄더백": "bag", "크로스백": "bag",
    "hat": "hat", "모자": "hat", "캡": "hat",
    "hood": "hood", "후드착용": "hood",
    "glasses": "glasses", "안경": "glasses",
}

AGE_HINT_SYNONYMS: Dict[str, str] = {
    # child
    "child": "child", "kid": "child", "boy": "child", "girl": "child",
    "남아": "child", "여아": "child", "아이": "child", "어린이": "child", "초등": "child",
    "유아": "child", "아기": "child", "미취학": "child", "학생": "child", "남학생": "child", "여학생": "child",
    # adult
    "adult": "adult", "man": "adult", "woman": "adult",
    "성인": "adult", "남성": "adult", "여성": "adult", "남자": "adult", "여자": "adult",
    # unknown
    "unknown": "unknown",
}


def canonicalize_value(key: KeyEnum, value: str) -> str:
    """
    Convert fuzzy/KO/EN values into exact whitelist values where possible.
    If cannot map, return normalized lowercase stripped token (may be dropped later).
    """
    raw = value.strip()
    norm = _lower_clean(raw)

    if key in (KeyEnum.TOP_COLOR, KeyEnum.BOTTOM_COLOR):
        return COLOR_SYNONYMS.get(raw, COLOR_SYNONYMS.get(norm, norm))

    if key == KeyEnum.TOP_TYPE:
        return TOP_SYNONYMS.get(raw, TOP_SYNONYMS.get(norm, norm))

    if key == KeyEnum.BOTTOM_TYPE:
        return BOTTOM_SYNONYMS.get(raw, BOTTOM_SYNONYMS.get(norm, norm))

    if key == KeyEnum.ITEMS:
        return ITEM_SYNONYMS.get(raw, ITEM_SYNONYMS.get(norm, norm))

    if key == KeyEnum.AGE_HINT:
        return AGE_HINT_SYNONYMS.get(raw, AGE_HINT_SYNONYMS.get(norm, norm))

    return norm


def normalize_clause(c: Clause) -> Clause:
    """Return a new clause with canonicalized value."""
    return Clause(type=c.type, key=c.key, op=c.op, value=canonicalize_value(c.key, c.value))


def is_color_key(key: KeyEnum) -> bool:
    return key in {KeyEnum.TOP_COLOR, KeyEnum.BOTTOM_COLOR}


# ---------------------------------------------------------------------------
# 5. Post-Processor (Contract Safe + Demo Policy)
# ---------------------------------------------------------------------------

class RepairStats(BaseModel):
    dropped_invalid_value: int = 0
    downgraded_items_to_should: int = 0
    downgraded_color_to_should: int = 0
    downgraded_extra_musts: int = 0
    upgraded_age_to_must: int = 0


def _downgrade_to_should(c: Clause, reason: str, notes: List[str]) -> Clause:
    if c.type == "must":
        notes.append(reason)
        return Clause(type="should", key=c.key, op=c.op, value=c.value)
    return c


def calculate_confidence(base: float, notes: Sequence[str], stats: RepairStats) -> float:
    """
    Practical heuristic:
      - Each note: -0.03
      - Each dropped_invalid_value: additional -0.05
      - If age_hint present and must: +0.05 (bounded)
    """
    penalty = len(notes) * 0.03 + stats.dropped_invalid_value * 0.05
    bonus = 0.05 if stats.upgraded_age_to_must > 0 else 0.0
    final = (base - penalty + bonus)
    return float(max(0.0, min(1.0, round(final, 2))))


def normalize_clauses(clauses: List[Clause], notes: List[str]) -> Tuple[List[Clause], RepairStats]:
    """
    Steps:
      A) canonicalize values
      B) whitelist validate (drop invalid)
      C) enforce demo policy: items/color => should-only
      D) ensure age_hint priority
      E) ensure must <= 2
    """
    stats = RepairStats()

    # A) canonicalize
    canon = [normalize_clause(c) for c in clauses]

    # B) whitelist validation
    valid: List[Clause] = []
    for c in canon:
        whitelist = VALUE_WHITELIST.get(c.key)
        if whitelist and c.value not in whitelist:
            notes.append(f"dropped_invalid_value:{c.key}={c.value}")
            stats.dropped_invalid_value += 1
            continue
        valid.append(c)

    # C) demo policy: items => should-only
    tmp: List[Clause] = []
    for c in valid:
        if c.key == KeyEnum.ITEMS:
            before = c.type
            c2 = _downgrade_to_should(c, "items_should_only", notes)
            if before == "must" and c2.type == "should":
                stats.downgraded_items_to_should += 1
            tmp.append(c2)
        else:
            tmp.append(c)

    # C-2) demo policy: colors => should-only
    valid2: List[Clause] = []
    for c in tmp:
        if is_color_key(c.key):
            before = c.type
            c2 = _downgrade_to_should(c, "color_should_only", notes)
            if before == "must" and c2.type == "should":
                stats.downgraded_color_to_should += 1
            valid2.append(c2)
        else:
            valid2.append(c)

    # D) age_hint priority: if exists, ensure at least one age_hint is must
    age_candidates = [c for c in valid2 if c.key == KeyEnum.AGE_HINT]
    if age_candidates:
        # pick first age_hint; make it must
        chosen = age_candidates[0]
        rebuilt: List[Clause] = []
        for c in valid2:
            if c is chosen:
                if c.type == "should":
                    notes.append("auto_upgraded_age_to_must")
                    stats.upgraded_age_to_must += 1
                rebuilt.append(Clause(type="must", key=c.key, op=c.op, value=c.value))
            else:
                rebuilt.append(c)
        valid2 = rebuilt

    # E) must <= 2, stable order
    musts = [c for c in valid2 if c.type == "must"]
    if len(musts) > 2:
        # keep first two musts, downgrade the rest
        kept = 0
        rebuilt = []
        for c in valid2:
            if c.type == "must":
                kept += 1
                if kept > 2:
                    rebuilt.append(Clause(type="should", key=c.key, op=c.op, value=c.value))
                    stats.downgraded_extra_musts += 1
                else:
                    rebuilt.append(c)
            else:
                rebuilt.append(c)
        notes.append("auto_downgraded_extra_musts")
        valid2 = rebuilt

    return valid2, stats


# ---------------------------------------------------------------------------
# 6. Prompt Builder (Korean-focused rules)
# ---------------------------------------------------------------------------

def build_system_prompt() -> str:
    # Keep it concise but explicit; rely on structured outputs rather than "strong words".
    return f"""
You convert Korean/English appearance descriptions into a strict DSL.

Return ONLY a JSON object that matches the provided schema.

Rules:
- target is always "person".
- clauses[].type is "must" or "should". MUST count <= 2.
- key/op constraints:
  - items => op must be "contains"
  - age_hint => op must be "eq"
- Ignore gender/sex. If user mentions gender, add note "ignored_gender".
- Ignore height/weight/shoes unless it maps to existing keys. Add note "ignored_non_v1_fields" if present.

Canonical values (output must use EXACT values):
- age_hint: {sorted(list(VALID_AGE))}
- colors (top/bottom): {sorted(list(VALID_COLORS))}
- top.type: {sorted(list(VALID_TOP))}
- bottom.type: {sorted(list(VALID_BOTTOM))}
- items: {sorted(list(VALID_ITEMS))}

Korean mappings (examples):
- Age:
  - "남아/여아/학생/초등/유아/아기/미취학/아이" -> age_hint="child"
  - "성인/남성/여성/남자/여자" -> age_hint="adult"
- Colors:
  - "검정/검은/흑"->black, "흰/하양"->white, "회색/그레이"->gray,
    "파랑/파란"->blue, "빨강/빨간"->red, "초록"->green, "노랑/노란"->yellow,
    "남색/네이비" -> blue
- Clothing:
  - "후드/후드티"->hoodie, "자켓/점퍼"->jacket, "패딩/롱패딩/외투"->coat,
    "티/티셔츠/반팔"->tshirt, "셔츠/교복 셔츠"->shirt, "니트/조끼"->sweater
  - "청바지"->jeans, "슬랙스/면바지/카고팬츠"->pants, "치마"->skirt, "반바지"->shorts
- Items:
  - "책가방/백팩"->backpack, "가방"->bag, "모자"->hat, "안경"->glasses

Output guidance:
- Prefer age_hint as a must when clearly stated.
- Use should for uncertain hints like "추정/같아 보임/처럼 보임".
""".strip()


# ---------------------------------------------------------------------------
# 7. Parser (Responses API structured parse)
# ---------------------------------------------------------------------------

class SearchQueryParser:
    def __init__(self, model: str = DEFAULT_MODEL):
        self.client = _new_client()
        self.model = model
        self.system_prompt = build_system_prompt()

    def parse(self, user_text: str) -> dict:
        notes: List[str] = []
        try:
            response = self.client.responses.parse(
                model=self.model,
                input=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_text},
                ],
                text_format=SearchCommandLLM,
                # Optional tuning knobs (safe defaults)
                temperature=0,
            )

            parsed: SearchCommandLLM = response.output_parsed

            # Notes init
            if parsed.notes:
                notes.extend(parsed.notes)

            # Heuristic notes for non-v1 fields (simple regex scan)
            if re.search(r"\b\d{2,3}\s*cm\b|키\s*\d{2,3}|몸무게|kg|신발|운동화|구두", user_text):
                notes.append("ignored_non_v1_fields")
            if re.search(r"남자|여자|남성|여성|남아|여아|남학생|여학생", user_text):
                # even if age_hint uses these, gender itself is ignored; keep as a note
                notes.append("ignored_gender")

            notes = dedupe_preserve_order(notes)

            clauses, stats = normalize_clauses(parsed.clauses, notes)

            notes = dedupe_preserve_order(notes)

            final_conf = calculate_confidence(parsed.confidence, notes, stats)

            out = SearchCommandOut(
                raw_text=user_text,
                target=parsed.target,
                clauses=clauses,
                confidence=final_conf,
                notes=notes or None,
            )
            return out.model_dump()

        except Exception:
            # Do not leak internal exception detail to edge payload.
            # Log exception details in your server logs if needed.
            out = SearchCommandOut(
                raw_text=user_text,
                target=TargetEnum.PERSON,
                clauses=[],
                confidence=0.0,
                notes=["parse_failed_fallback"],
            )
            return out.model_dump()


# ---------------------------------------------------------------------------
# 8. Execution Test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = SearchQueryParser()

    queries = [
        "12세 남아, 회색 후드에 검정 카고팬츠, 이어폰 착용 추정.",
        "160cm, 남학생, 안경 착용, 브랜드 로고가 큰 검은색 롱패딩, 아디다스 트레이닝 바지, 빨간색 운동화",
        "11세 남자아이, 교복 셔츠에 남색 조끼, 검정 슬랙스",
        "노란색 우비를 입고 파란색 장화를 신은 5세 여아",
        "남자아이, 카키바지, 파란 책가방, 검정후드, 안경",
    ]

    print("=" * 60)
    print("DSL Parser v1 (Contract-Safe / KO-Normalized)")
    print("=" * 60)

    for q in queries:
        result = parser.parse(q)
        print(f"\nUser Input: {q}")
        print(json.dumps(result, indent=2, ensure_ascii=False))
