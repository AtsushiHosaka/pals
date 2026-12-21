"""Problem set for the local proof-trace run: the translator's fixed 100, more catalog proofs, fixtures."""
import json, random, re, sys
from pathlib import Path

REPO, LT, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
# 4th argument: directory of the 44-case undergraduate corpus (*.lean). It is not in this repository.
UNDERGRAD = Path(sys.argv[4]) if len(sys.argv) > 4 else None
TOP = re.compile(r"^(theorem|lemma|example|def|noncomputable|structure|instance|abbrev|namespace|section|end|open|variable|universe|set_option|import|#|/-|--|@\[|private|attribute|local|scoped|class|inductive)\b|^(--|/-|#|@\[)")
HEADER = re.compile(r"^(import|open|universe|set_option|namespace|section|end|variable|noncomputable section)\b")


def blocks(path):
    lines = path.read_text().splitlines()
    starts = [i for i, line in enumerate(lines) if line and not line[0].isspace() and TOP.match(line)]
    starts.append(len(lines))
    header, index = [], 0
    for a, b in zip(starts, starts[1:]):
        chunk = "\n".join(lines[a:b]).rstrip()
        if HEADER.match(lines[a]):
            header.append(chunk)
        elif re.match(r"^(theorem|lemma|example)\b", lines[a]):
            if not re.search(r":=\s*by\b", chunk):
                continue
            index += 1
            name = f"cat_{path.stem.replace('-', '_').replace('.', '_')}_{index}"
            chunk = re.sub(r"^example\b", f"theorem {name}", chunk)
            chunk = re.sub(r"^(theorem|lemma)\s+[^\s({\[:]+", rf"\1 {name}", chunk)
            yield name, "\n".join(header) + "\n\n" + chunk + "\n"


fixed = json.loads((LT / "benchmarks/coverage/cases.json").read_text())["cases"]
cases = [{"name": c["name"], "set": "fixed100", "file": c["file"], "src": c["src"]} for c in fixed]
bodies = {c["src"].split(":=", 1)[1].strip() for c in fixed}
pool = [(p, n, s) for p in sorted((REPO / "docs").glob("*.lean")) for n, s in blocks(p)
        if s.split(":=", 1)[1].strip() not in bodies]
for p, n, s in random.Random(20261221).sample(pool, min(150, len(pool))):
    cases.append({"name": n, "set": "catalog150", "file": str(p.relative_to(REPO)), "src": s})
for folder in ("holdout", "regression-fixtures", "fixtures"):
    for p in sorted((LT / "benchmarks" / folder).glob("*.lean")):
        src = p.read_text()
        cases.append({"name": f"fx_{folder[:4]}_{p.stem.replace('-', '_')}", "set": "translator_fixtures",
                      "file": f"benchmarks/{folder}/{p.name}", "src": src})
if UNDERGRAD is None or not any(UNDERGRAD.glob("*.lean")):
    sys.exit("undergrad corpus missing: pass its directory as the 4th argument (the 44-case set cannot be rebuilt without it)")
for p in sorted(UNDERGRAD.glob("*.lean")):
    for n, s in blocks(p):
        cases.append({"name": f"ug_{p.stem}_{n.rsplit('_', 1)[1]}", "set": "undergrad", "file": p.name,
                      "src": s.replace(n, f"ug_{p.stem}_{n.rsplit('_', 1)[1]}")})
OUT.write_text(json.dumps(cases, ensure_ascii=False, indent=1))
from collections import Counter
print(len(cases), Counter(c["set"] for c in cases), "pool", len(pool))
