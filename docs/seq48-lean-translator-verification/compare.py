import json, collections, sys


def load(d):
    return {json.loads(l)["name"]: json.loads(l) for l in open(d)}


A, B = load(sys.argv[1]), load(sys.argv[2])
print(len(B), collections.Counter(r["outcome"] for r in B.values()))
for s in ["fixed100", "catalog150", "undergrad", "translator_fixtures"]:
    for n, R in (("old", A), ("new", B)):
        ok = [r for r in R.values() if r["set"] == s and r["outcome"] == "ok"]
        print(s, n, len(ok), "steps", sum(r["steps"] for r in ok), "opaque", sum(r["opaque"] for r in ok),
              "docs_opaque", sum(r["opaque"] > 0 for r in ok))
ok = [r for r in B.values() if r["outcome"] == "ok"]
q = lambda v: (lambda v: (v[0], v[len(v) // 2], v[int(len(v) * .95)], v[-1]))(sorted(v))
for k in ["extract_ms", "capture_s", "peak_mb", "compile_s"]:
    print(k, q([r[k] for r in ok]))
print(collections.Counter(k for r in ok for k in r["opaque_kinds"]).most_common(8))
print("diff outcome", [n for n in A if A[n]["outcome"] != B[n]["outcome"]])
print("reload", collections.Counter((r["reload_same"], r["get_en"]) for r in ok))
