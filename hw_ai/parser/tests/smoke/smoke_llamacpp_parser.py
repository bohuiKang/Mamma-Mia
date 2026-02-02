import os

STRICT = os.environ.get("STORY3_1_STRICT_LLAMA", "0") == "1"

try:
    from story3_1_parser.src.qwen_parser import QwenParser
except Exception as e:
    print("[SKIP] failed to import QwenParser (likely missing llama-cpp-python).")
    print("       error:", repr(e))
    print("       hint : pip install llama-cpp-python (platform-specific wheel may be required)")
    raise SystemExit(1 if STRICT else 0)

try:
    p = QwenParser(
        model_path="models/gguf/qwen2-1_5b-instruct-q4_k_m.gguf",
        n_ctx=1024,
        n_threads=6,
        n_gpu_layers=999,
        verbose=False,
    )
except Exception as e:
    print("[SKIP] failed to initialize QwenParser (likely missing llama_cpp or model path).")
    print("       error:", repr(e))
    print("       hint : ensure llama-cpp-python installed and GGUF exists at models/gguf/...")
    raise SystemExit(1 if STRICT else 0)

tests = [
    ("red shirt person", {"top.color": "red", "top.type": "shirt"}),
    ("person wearing a red shirt", {"top.color": "red", "top.type": "shirt"}),
    ("red top shirt person", {"top.color": "red", "top.type": "shirt"}),
]


def kv(obj):
    out = {}
    for c in obj.get("clauses", []):
        out[c["key"]] = c["value"]
    return out


ok = True
for text, expect in tests:
    r = p.parse(text).obj
    got = kv(r)
    for k, v in expect.items():
        if got.get(k) != v:
            ok = False
            print("[FAIL]", text, "need", k, v, "got", got.get(k), "obj", r)
        else:
            print("[OK]", text, k, v)

print("ALL_OK =", ok)
raise SystemExit(0 if ok else 1)
