from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Optional

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

from prompts import SYSTEM_PROMPT, WHITELIST_KEYS
from normalize import normalize_value
from validate import load_schema, validate_or_raise

from dotenv import load_dotenv
load_dotenv(dotenv_path=".env")


# =========================
# Jetson-specific safeguard
# =========================
def _disable_hf_warmup_if_jetson():
    """
    Hugging Face caching allocator warmup can crash on Jetson (NvMap ENOMEM).
    Disable it only on Jetson/ARM to keep desktop/server behavior unchanged.
    """
    if os.uname().machine == "aarch64":
        import transformers.modeling_utils as mu
        mu.caching_allocator_warmup = lambda *args, **kwargs: None


DEFAULT_MODEL_PATH = os.environ.get("QWEN_MODEL_PATH", "models/Qwen2-1.5B-Instruct")
DEFAULT_SCHEMA_PATH = os.environ.get("QWEN_SCHEMA_PATH", "story3_1_parser/schema_v1.json")

FENCE_JSON_RE = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)
JSON_TAG_RE   = re.compile(r"<JSON>\s*(\{.*?\})\s*</JSON>", re.S)

# ---- Quality guards (key/value compatibility) ----
COLOR_SET = {"red","black","white","blue","green","yellow","gray","brown","pink","purple","orange"}
TYPE_SET  = {"hoodie","coat","jacket","shirt","pants","jeans","shorts","skirt"}
ITEM_SET  = {"bag","backpack","hat","umbrella","phone"}
AGE_SET   = {"child","adult","elder"}


@dataclass
class ParserResult:
    obj: dict[str, Any]
    raw_output: str
    attempts: int


class QwenParser:
    def __init__(
        self,
        model_path: str = DEFAULT_MODEL_PATH,
        schema_path: str = DEFAULT_SCHEMA_PATH,
    ):
        _disable_hf_warmup_if_jetson()

        self.model_path = model_path
        self.schema_path = schema_path
        self.schema = load_schema(schema_path)

        self.tokenizer = AutoTokenizer.from_pretrained(
            model_path,
            trust_remote_code=True
        )

        self.model = AutoModelForCausalLM.from_pretrained(
            model_path,
            device_map="auto",
            trust_remote_code=True,
            low_cpu_mem_usage=True,
            torch_dtype=torch.float16,
        )
        self.model.eval()

    def _build_chat_prompt(self, raw_text: str) -> str:
        user = f"""Parse the following input into the JSON schema.
Return ONLY one JSON object wrapped exactly like:
<JSON>...</JSON>

IMPORTANT:
- Output MUST start with "<JSON>" and end with "</JSON>".
- The content between tags MUST be a valid JSON object.

Input: {raw_text}
"""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ]

        if hasattr(self.tokenizer, "apply_chat_template"):
            return self.tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        return SYSTEM_PROMPT + "\n\n" + user

    @torch.no_grad()
    def _generate(self, prompt: str, max_new_tokens: int = 192) -> str:
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)
        out = self.model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            temperature=None,
            top_p=None,
            top_k=None,
            use_cache=True,
            eos_token_id=self.tokenizer.eos_token_id,
            pad_token_id=self.tokenizer.eos_token_id,
        )
        return self.tokenizer.decode(out[0], skip_special_tokens=True)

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
            if key.endswith(".color"):
                if val_norm not in COLOR_SET:
                    notes.append(f"dropped_invalid_color:{val_norm}")
                    continue

            if key.endswith(".type"):
                if val_norm not in TYPE_SET:
                    notes.append(f"dropped_invalid_type:{val_norm}")
                    continue

            if key == "item":
                if val_norm not in ITEM_SET:
                    notes.append(f"dropped_invalid_item:{val_norm}")
                    continue

            if key == "age_hint":
                if val_norm not in AGE_SET:
                    notes.append(f"dropped_invalid_age:{val_norm}")
                    continue

            fixed.append({"type": ctype, "key": key, "op": op, "value": val_norm})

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

        prompt = self._build_chat_prompt(raw_text)

        attempts += 1
        last_text = self._generate(prompt)
        try:
            obj = self._extract_json(last_text)
        except Exception:
            obj = None

        if obj is None:
            attempts += 1
            reprompt = self._build_chat_prompt(
                raw_text + "\n\nIMPORTANT: Output ONLY <JSON>...</JSON> and nothing else."
            )
            last_text = self._generate(reprompt)
            try:
                obj = self._extract_json(last_text)
            except Exception:
                obj = None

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
