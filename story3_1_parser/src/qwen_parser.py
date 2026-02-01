from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

try:
    from llama_cpp import Llama  # type: ignore
except Exception:  # pragma: no cover
    Llama = None  # type: ignore[assignment]

from .prompts import SYSTEM_PROMPT, WHITELIST_KEYS
from .normalize import normalize_value
from story3_1_parser.normalize import COLOR_SET, TYPE_SET, ITEM_SET, AGE_SET
from .validate import load_schema, validate_or_raise


# -------------------------
# Defaults (stable paths)
# -------------------------
DEFAULT_MODEL_PATH = os.environ.get(
    "QWEN_MODEL_PATH",
    "models/gguf/qwen2-1_5b-instruct-q4_k_m.gguf",
)

DEFAULT_SCHEMA_PATH = os.environ.get(
    "QWEN_SCHEMA_PATH",
    str(Path(__file__).resolve().parents[1] / "schema_v1.json"),  # story3_1_parser/schema_v1.json
)

FENCE_JSON_RE = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)
JSON_TAG_RE = re.compile(r"<JSON>\s*(\{.*?\})\s*</JSON>", re.S)


@dataclass
class ParserResult:
    obj: dict[str, Any]
    raw_output: str
    attempts: int


class QwenParser:
    """
    Qwen DSL parser (GGUF via llama.cpp).

    - model_path: GGUF path
    - n_ctx/n_threads/n_gpu_layers: llama.cpp runtime tuning
    - verbose: llama.cpp logs
    """

    def __init__(
        self,
        model_path: str = DEFAULT_MODEL_PATH,
        schema_path: str = DEFAULT_SCHEMA_PATH,
        *,
        n_ctx: int = 1024,
        n_threads: int = 6,
        n_gpu_layers: int = 999,
        verbose: bool = False,
    ):
        self.model_path = model_path
        self.schema_path = schema_path
        self.schema = load_schema(schema_path)

        if Llama is None:
            raise ImportError(
                "llama_cpp is not installed. Install with: pip install llama-cpp-python "
                "(or use a platform-specific wheel suitable for your environment)."
            )

        if not Path(model_path).exists():
            raise ValueError(f"Model path does not exist: {model_path}")

        # llama.cpp GGUF runtime
        self.llm = Llama(
            model_path=model_path,
            n_ctx=n_ctx,
            n_threads=n_threads,
            n_gpu_layers=n_gpu_layers,
            verbose=verbose,
        )

    def _build_user_prompt(self, raw_text: str) -> str:
        return f"""Parse the following input into the JSON schema.
Return ONLY one JSON object wrapped exactly like:
<JSON>...</JSON>

IMPORTANT:
- Output MUST start with "<JSON>" and end with "</JSON>".
- The content between tags MUST be a valid JSON object.

Input: {raw_text}
"""

    def _generate(self, raw_text: str, max_tokens: int = 192) -> str:
        # use chat completion to respect chat_template in gguf metadata
        out = self.llm.create_chat_completion(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": self._build_user_prompt(raw_text)},
            ],
            max_tokens=max_tokens,
            temperature=0.0,
            # Qwen2 GGUF commonly uses <|im_end|> as end marker
            stop=["<|im_end|>"],
        )
        return out["choices"][0]["message"]["content"]

    # ---- robust JSON candidate extraction ----
    def _try_parse_brace_balanced(self, text: str, start: int) -> Optional[dict]:
        depth = 0
        end = None
        for i in range(start, len(text)):
            ch = text[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if end is None:
            return None
        candidate = text[start:end]
        try:
            return json.loads(candidate)
        except Exception:
            return None

    def _looks_like_dsl(self, obj: Any) -> bool:
        if not isinstance(obj, dict):
            return False
        if obj.get("schema_version") != "v1":
            return False
        if obj.get("target") != "person":
            return False
        if "clauses" not in obj:
            return False
        if "confidence" not in obj or "notes" not in obj:
            return False
        return True

    def _extract_json(self, text: str) -> dict:
        m = FENCE_JSON_RE.search(text)
        if m:
            return json.loads(m.group(1))

        m = JSON_TAG_RE.search(text)
        if m:
            return json.loads(m.group(1))

        starts = [m.start() for m in re.finditer(r"\{", text)]
        for s in reversed(starts):
            obj = self._try_parse_brace_balanced(text, s)
            if obj is None:
                continue
            if self._looks_like_dsl(obj):
                return obj

        for s in reversed(starts):
            obj = self._try_parse_brace_balanced(text, s)
            if obj is not None and isinstance(obj, dict):
                return obj

        raise ValueError("No JSON found.")

    def _auto_fix(self, obj: dict, raw_text: str) -> dict:
        notes = list(obj.get("notes") or [])

        obj["schema_version"] = "v1"
        obj["raw_text"] = raw_text
        obj["target"] = "person"

        clauses = obj.get("clauses") or []
        if not isinstance(clauses, list):
            clauses = []
            notes.append("clauses_not_list_reset")

        fixed: list[dict[str, str]] = []
        must_count = 0

        for c in clauses:
            if not isinstance(c, dict):
                continue

            ctype = str(c.get("type", "should")).strip().lower()
            key = str(c.get("key", "")).strip()
            op = str(c.get("op", "eq")).strip().lower()
            val = c.get("value", "")

            if ctype not in ("must", "should"):
                ctype = "should"
                notes.append("invalid_clause_type_to_should")

            if key not in WHITELIST_KEYS:
                notes.append(f"removed_unknown_key:{key}")
                continue

            if op != "eq":
                op = "eq"
                notes.append("op_forced_eq")

            if ctype == "must":
                must_count += 1
                if must_count > 2:
                    ctype = "should"
                    notes.append("downgraded_must_to_should")

            val_norm = normalize_value(key, str(val))
            if not val_norm:
                continue

            # --------------------------
            # Quality: key/value sanity
            # --------------------------
            if key.endswith(".color") and val_norm not in COLOR_SET:
                notes.append(f"dropped_invalid_color:{val_norm}")
                continue

            if key.endswith(".type") and val_norm not in TYPE_SET:
                notes.append(f"dropped_invalid_type:{val_norm}")
                continue

            if key == "item" and val_norm not in ITEM_SET:
                notes.append(f"dropped_invalid_item:{val_norm}")
                continue

            if key == "age_hint" and val_norm not in AGE_SET:
                notes.append(f"dropped_invalid_age:{val_norm}")
                continue

            fixed.append({"type": ctype, "key": key, "op": op, "value": val_norm})

        obj["clauses"] = fixed[:12]

        # --------------------------
        # Raw-text salvage (NO inference)
        # - If input explicitly contains a known token but model placed it wrongly,
        #   salvage it into the correct key.
        # --------------------------
        raw_l = (raw_text or "").lower()

        def _has_key(k: str) -> bool:
            return any(isinstance(x, dict) and x.get("key") == k for x in obj.get("clauses", []))

        # salvage type tokens -> top.type / bottom.type (only if explicitly present)
        for tt in TYPE_SET:
            if tt in raw_l:
                # pick top.type by default (safer for "shirt/hoodie/coat/jacket")
                if tt in {"pants", "jeans", "shorts", "skirt"}:
                    if not _has_key("bottom.type"):
                        fixed.append({"type": "should", "key": "bottom.type", "op": "eq", "value": tt})
                else:
                    if not _has_key("top.type"):
                        fixed.append({"type": "should", "key": "top.type", "op": "eq", "value": tt})

        # salvage color tokens -> prefer top.color unless bottom-word exists
        for cc in COLOR_SET:
            if cc in raw_l:
                if (
                    ("pants" in raw_l or "jeans" in raw_l or "shorts" in raw_l or "skirt" in raw_l)
                    and not _has_key("bottom.color")
                ):
                    fixed.append({"type": "should", "key": "bottom.color", "op": "eq", "value": cc})
                elif not _has_key("top.color"):
                    fixed.append({"type": "should", "key": "top.color", "op": "eq", "value": cc})

        obj["clauses"] = fixed[:12]

        try:
            conf_f = float(obj.get("confidence", 0.0))
        except Exception:
            conf_f = 0.0
            notes.append("confidence_invalid_reset")

        obj["confidence"] = max(0.0, min(1.0, conf_f))
        obj["notes"] = notes[:20]
        return obj

    def parse(self, raw_text: str) -> ParserResult:
        attempts = 0
        last_text = ""

        # 1st try
        attempts += 1
        last_text = self._generate(raw_text)
        try:
            obj = self._extract_json(last_text)
        except Exception:
            obj = None

        # 2nd try (stronger instruction)
        if obj is None:
            attempts += 1
            last_text = self._generate(raw_text + "\n\nIMPORTANT: Output ONLY <JSON>...</JSON> and nothing else.")
            try:
                obj = self._extract_json(last_text)
            except Exception:
                obj = None

        # fallback
        if obj is None:
            fallback = {
                "schema_version": "v1",
                "raw_text": raw_text,
                "target": "person",
                "clauses": [],
                "confidence": 0.0,
                "notes": ["parse_failed_fallback"],
            }
            return ParserResult(obj=fallback, raw_output=last_text, attempts=attempts)

        obj = self._auto_fix(obj, raw_text)

        try:
            validate_or_raise(obj, self.schema)
        except Exception:
            notes = (obj.get("notes") or []) + ["schema_validation_failed_fallback"]
            fallback = {
                "schema_version": "v1",
                "raw_text": raw_text,
                "target": "person",
                "clauses": [],
                "confidence": 0.0,
                "notes": notes[-5:],
            }
            return ParserResult(obj=fallback, raw_output=last_text, attempts=attempts)

        return ParserResult(obj=obj, raw_output=last_text, attempts=attempts)
