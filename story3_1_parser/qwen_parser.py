from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

from prompts import SYSTEM_PROMPT, WHITELIST_KEYS
from normalize import normalize_value
from validate import load_schema, validate_or_raise

DEFAULT_MODEL_PATH = os.environ.get("QWEN_MODEL_PATH", "models/Qwen2-1.5B-Instruct")
DEFAULT_SCHEMA_PATH = os.environ.get("QWEN_SCHEMA_PATH", "story3_1_parser/schema_v1.json")

FENCE_JSON_RE = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)
JSON_TAG_RE   = re.compile(r"<JSON>\s*(\{.*?\})\s*</JSON>", re.S)
JSON_OBJ_RE   = re.compile(r"(\{.*?\})", re.S)

@dataclass
class ParserResult:
    obj: dict[str, Any]
    raw_output: str
    attempts: int

class QwenParser:
    def __init__(self, model_path: str = DEFAULT_MODEL_PATH, schema_path: str = DEFAULT_SCHEMA_PATH):
        self.model_path = model_path
        self.schema_path = schema_path
        self.schema = load_schema(schema_path)

        self.tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path,
            device_map="auto",
            trust_remote_code=True,
            low_cpu_mem_usage=True
        )
        self.model.eval()

    def _build_chat_prompt(self, raw_text: str) -> str:
        # Qwen 계열은 chat template이 있는 경우가 많아서 이걸 쓰는 게 가장 안정적
        user = f"""Parse the following input into the JSON schema.
Return ONLY one JSON object wrapped exactly like:
<JSON>{{...}}</JSON>

Input: {raw_text}
"""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ]

        # apply_chat_template이 없을 수도 있어서 방어
        if hasattr(self.tokenizer, "apply_chat_template"):
            return self.tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        # fallback
        return SYSTEM_PROMPT + "\n\n" + user

    @torch.no_grad()
    def _generate(self, prompt: str, max_new_tokens: int = 96) -> str:
        inputs = self.tokenizer(prompt, return_tensors="pt").to(self.model.device)
        out = self.model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            use_cache=True,
            eos_token_id=self.tokenizer.eos_token_id,
            pad_token_id=self.tokenizer.eos_token_id,
        )
        return self.tokenizer.decode(out[0], skip_special_tokens=True)

    def _extract_json(self, text: str) -> dict:
        # 1) ```json ... ``` fenced block
        m = FENCE_JSON_RE.search(text)
        if m:
            return json.loads(m.group(1))

        # 2) <JSON> ... </JSON>
        m = JSON_TAG_RE.search(text)
        if m:
            return json.loads(m.group(1))

        # 3) fallback: first json-like object (non-greedy)
        m = JSON_OBJ_RE.search(text)
        if not m:
            raise ValueError("No JSON found.")
        return json.loads(m.group(1))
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

        # attempt 1
        attempts += 1
        last_text = self._generate(prompt)
        try:
            obj = self._extract_json(last_text)
        except Exception:
            obj = None

        # attempt 2 reprompt (더 강하게)
        if obj is None:
            attempts += 1
            reprompt = self._build_chat_prompt(
                raw_text + "\n\nIMPORTANT: Output ONLY <JSON>{...}</JSON> and nothing else."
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
                "notes": ["parse_failed_fallback"]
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
                "notes": notes[-5:]
            }
            return ParserResult(obj=fallback, raw_output=last_text, attempts=attempts)

        return ParserResult(obj=obj, raw_output=last_text, attempts=attempts)
