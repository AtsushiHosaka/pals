"""#188 real-judge check: the recorded ambiguous question through attempt(), complete-batch route."""
import hashlib, json, subprocess, sys, threading, time, argparse, concurrent.futures
from pathlib import Path
from uuid import uuid4
from pals_agent import recipe_semantic
from pals_agent.openai import OpenAIError, OpenAIResponsesClient
from pals_agent.recipe_local_retrieval import rank
from pals_agent.recipe_semantic_contract import BATCH_SCHEMA, CONTENT_SCHEMA, digest
from pals_agent.usage import usage_scope

REPO = "<pals-agent checkout>"
PRICE = {"gpt-6-luna": (0.10, 0.50), "gpt-6.1-terra": (1.25, 5.00)}
CARDS = "testdata/textbook-catalog-v1/generated"
TWO_D = "textbook.fourier_convex_numeric.cauchy_schwarz_two_dimensional"
FINITE = "textbook.fourier_convex_numeric.cauchy_schwarz_finite_sum"
AMBIGUOUS = "実数を並べた二つの組で、対応する数どうしを掛けて全部足した値の二乗が、それぞれの二乗和を掛けたもの以下になるのはなぜ？"
EXPLICIT_2D = "実数を2個ずつ並べた二つの組 (a, b) と (c, d) について、(ac+bd) の二乗が (a²+b²)(c²+d²) 以下になるのはなぜ？"

def show(path):
    return subprocess.check_output(["git", "-C", REPO, "show", path], text=True)

def card(recipe_id):
    cand = next(c for c in json.loads(show(f"fbbc001:{CARDS}/search-candidates.json"))["candidates"] if c["recipe_id"] == recipe_id)
    man = json.loads(show(f"fbbc001:{CARDS}/manifests/{recipe_id}.json"))
    target = man["target_source"]
    keys = ("recipe_id","recipe_revision","statement","domain","assumptions","quantifiers","conclusion","proof_method_tag","answer")
    return {**{k: cand[k] for k in keys}, "target_source": target,
            "lean_code": f"import Mathlib\n\nexample : {target} := {man['proof_body']}\n"}

def seeds():
    base = "a7454da:testdata/requested-math-seeds-v1"
    out = []
    for case in json.loads(show(f"{base}/corpus.json"))["cases"]:
        man = json.loads(show(f"{base}/publication/{case['id']}.json"))
        out.append({"recipe_id": case["id"], "recipe_revision": 1, "statement": case["statement"], "domain": case["family_id"],
                    "assumptions": case["assumptions"], "quantifiers": [], "conclusion": man["target_source"],
                    "proof_method_tag": None, "answer": case["answer"], "target_source": man["target_source"],
                    "lean_code": show(f"{base}/{case['source_path']}")})
    return out

def make_batch(request, claim, rows):
    toolchain = "a" * 64
    shown = [{**r, "entry_sha256": hashlib.sha256(r["recipe_id"].encode()).hexdigest(), "output_language": "ja",
              "lean_sha256": hashlib.sha256(r["lean_code"].encode()).hexdigest(),
              "answer_sha256": hashlib.sha256(r["answer"].encode()).hexdigest(),
              "compiler_receipt_sha256": "b" * 64, "toolchain_sha256": toolchain} for r in rows]
    shown.sort(key=lambda r: (r["recipe_id"], r["recipe_revision"], r["entry_sha256"]))
    v = {"schema_version": BATCH_SCHEMA, "request_id": request["id"], "claim_id": claim, "request_revision": 1,
         "request_context_sha256": digest({"statement": request["statement"], "context_turns": [], "output_language": "ja"}),
         "output_language": "ja", "toolchain_sha256": toolchain, "complete": True, "truncated": False, "reason": None,
         "total_count": len(shown), "recipes": shown}
    v["batch_sha256"] = digest({"schema_version": CONTENT_SCHEMA, "output_language": "ja", "toolchain_sha256": toolchain, "recipes": shown})
    return v

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True)
    ap.add_argument("--question", choices=["ambiguous", "explicit"], required=True)
    ap.add_argument("--finite", action="store_true")
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--cap", type=float, required=True)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    OUT = Path(__file__).parent / "results.jsonl"
    rows = [card(TWO_D)] + ([card(FINITE)] if a.finite else [])
    rows += seeds()[: 5 - len(rows)]
    text = AMBIGUOUS if a.question == "ambiguous" else EXPLICIT_2D
    if a.dry:
        req = {"id": str(uuid4()), "revision": 1, "statement": text, "output_language": "ja", "context_turns": [], "retry_count": 0, "formal_job_id": None, "project_id": None, "math_conventions": {"policy": "default", "choices": {}}}
        b = make_batch(req, str(uuid4()), rows)
        pins = {r["entry_sha256"]: r["recipe_id"] for r in b["recipes"]}
        print(len(rows), [pins[p] for p in rank(b["recipes"], text)])
        sys.exit()

    key = next(l.split("=", 1)[1].strip().strip("\"'") for l in Path("<private>/.env.local").read_text().splitlines() if l.startswith("OPENAI_API_KEY="))
    client = OpenAIResponsesClient(api_key=key)
    lock = threading.Lock()

    def spent():
        return sum(json.loads(l)["usd"] for l in OUT.read_text().splitlines()) if OUT.exists() else 0.0

    def one(i):
        with lock:
            if spent() >= a.cap:
                return "cap"
        req = {"id": str(uuid4()), "revision": 1, "statement": text, "output_language": "ja", "context_turns": [], "retry_count": 0,
               "formal_job_id": None, "project_id": None, "math_conventions": {"policy": "default", "choices": {}}}
        claim = str(uuid4())
        usage, t = [], time.monotonic()
        rec = {"arm": a.arm, "question": a.question, "finite": a.finite, "i": i}
        try:
            with usage_scope(usage.append):
                res = recipe_semantic.attempt(client, req, claim, lambda *_: make_batch(req, claim, rows), deadline=time.monotonic() + 90)
            ev = res.evidence.get("recipe_semantic_attempt") or res.evidence.get("recipe_semantic_correspondence") or next(iter(res.evidence.values()))
            rec["selected"] = res.answer["lean"]["recipe_id"].rsplit(".", 1)[-1] if res.answer else None
            rec["judges"] = {p: {"action": ev[p]["result"]["action"], "recipe": str(ev[p]["result"].get("recipe_id")).rsplit(".", 1)[-1],
                                 "conventions": ev[p]["result"].get("relevant_conventions")} for p in ("assessment", "review")}
        except (recipe_semantic.SemanticReuseError, OpenAIError) as e:
            rec["error"] = getattr(e, "code", type(e).__name__)
        rec["seconds"] = round(time.monotonic() - t, 2)
        rec["tokens"] = [[u["model"], u["input_tokens"], u["output_tokens"]] for u in usage]
        rec["usd"] = sum((u["input_tokens"] * PRICE[u["model"]][0] + u["output_tokens"] * PRICE[u["model"]][1]) / 1e6 for u in usage)
        with lock:
            with OUT.open("a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        recs = list(pool.map(one, range(a.n)))
    done = [r for r in recs if r != "cap"]
    from collections import Counter
    print("arm", a.arm, a.question, "finite" if a.finite else "", "n", len(done), "selected", Counter(r.get("selected", "ERR:" + r.get("error", "")) for r in done),
          "approvals", {p: sum(r.get("judges", {}).get(p, {}).get("action") == "reuse" for r in done) for p in ("assessment", "review")},
          "usd", round(sum(r["usd"] for r in done), 4), "total", round(spent(), 4))
