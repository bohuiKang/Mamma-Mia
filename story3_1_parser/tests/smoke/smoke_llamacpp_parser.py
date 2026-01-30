from story3_1_parser.src.qwen_parser import QwenParser

p = QwenParser(
    model_path="models/gguf/qwen2-1_5b-instruct-q4_k_m.gguf",
    n_ctx=1024, n_threads=6, n_gpu_layers=999, verbose=False,
)

tests = [
    ("red shirt person", {"top.color":"red", "top.type":"shirt"}),
    ("person wearing a red shirt", {"top.color":"red", "top.type":"shirt"}),
    ("red top shirt person", {"top.color":"red", "top.type":"shirt"}),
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
