"""Offline recall@K of the local lexical ranker at the 32-entry bound of the complete-batch route."""
import collections, hashlib, json, random, subprocess
import pals_agent.recipe_local_retrieval as m
REPO = "<pals-agent checkout>"
def show(p): return subprocess.check_output(["git", "-C", REPO, "show", p], text=True)
corpus = json.loads(show("origin/claude/recipe-semantic-judge:testdata/recipe-retrieval-eval-v1/corpus.json"))
cards = {c["recipe_id"]: c for c in json.loads(show("fbbc001:testdata/textbook-catalog-v1/generated/search-candidates.json"))["candidates"]}
for c in json.loads(show("a7454da:testdata/requested-math-seeds-v1/corpus.json"))["cases"]:
    cards[c["id"]] = {"statement": c["statement"], "answer": c["answer"]}
pos = [p for p in corpus["positives"] if p["recipe_id"] in cards]
ids = sorted(cards)
variants = {
    "statement": lambda c: c["statement"],
    "statement+answer": lambda c: c["statement"] + "\n" + c["answer"],
}
m.K = 10**9
for size in (13, 23, 32):
    for label, f in variants.items():
        ranks = collections.defaultdict(list)
        for n, p in enumerate(pos):
            rng = random.Random(f"{size}:{n}")
            chosen = [p["recipe_id"], *rng.sample([i for i in ids if i != p["recipe_id"]], size - 1)]
            rows = [{"entry_sha256": hashlib.sha256(i.encode()).hexdigest(), "statement": f(cards[i])} for i in chosen]
            order = m.rank(rows, p["text"])
            r = order.index(hashlib.sha256(p["recipe_id"].encode()).hexdigest()) + 1
            ranks["all"].append(r); ranks[p["set"]].append(r)
        print(size, label, {s: {f"@{k}": f"{sum(r<=k for r in v)/len(v):.3f}" for k in (1, 3, 5, 8)} | {"n": len(v)} for s, v in ranks.items()})
