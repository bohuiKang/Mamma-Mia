from __future__ import annotations

import json
from pathlib import Path

from qwen_parser import QwenParser

def main() -> None:
    cases_path = Path("story3_1_parser/tests/test_cases.json")
    cases = json.loads(cases_path.read_text(encoding="utf-8"))

    parser = QwenParser()

    ok = 0
    for i, raw in enumerate(cases, 1):
        r = parser.parse(raw)
        obj = r.obj
        passed = ("parse_failed_fallback" not in obj.get("notes", []))
        if passed:
            ok += 1

        print("=" * 80)
        print(f"[{i}/{len(cases)}] raw_text: {raw}")
        print(f"attempts: {r.attempts}")
        print("dsl_json:")
        print(json.dumps(obj, ensure_ascii=False, indent=2))

        if not passed:
            tail = (r.raw_output or "")[-800:]
            print("\nraw_output (tail):")
            print(tail)


    print("=" * 80)
    print(f"PASS (non-fallback): {ok}/{len(cases)}")

if __name__ == "__main__":
    main()
