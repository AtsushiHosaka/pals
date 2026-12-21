"""Drive verified-proof explanations through the real local API, acting as user and as worker.

Boundary: no model is called. The Lean candidate and the semantic verdict come from this script;
compile, capture, storage and the owner read are the real services.
"""
import hashlib, json, os, re, subprocess, sys, threading, time, urllib.error, urllib.request, uuid
from pathlib import Path

import rfc8785

API, COGNITO = "http://127.0.0.1:8010", "http://127.0.0.1:9239"
ENV = dict(l.split("=", 1) for l in Path(os.environ["LT_ENV"]).read_text().splitlines() if "=" in l and not l.startswith("#"))
CASES, OUT = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])
(OUT / "docs").mkdir(parents=True, exist_ok=True)
sha = lambda b: hashlib.sha256(b).hexdigest()
canon = lambda v: sha(rfc8785.dumps(v))
TOKEN = [None, 0.0]


def http(method, url, body=None, headers=None):
    request = urllib.request.Request(url, method=method, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, json.loads(response.read() or b"null")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"null")


def user():
    if time.time() - TOKEN[1] > 1800:
        status, body = http("POST", COGNITO + "/", {"AuthFlow": "USER_PASSWORD_AUTH", "ClientId": ENV["PALS_COGNITO_APP_CLIENT_ID"],
            "AuthParameters": {"USERNAME": ENV["PALS_LOCAL_COGNITO_EMAIL"], "PASSWORD": ENV["PALS_LOCAL_COGNITO_PASSWORD"]}},
            {"Content-Type": "application/x-amz-json-1.1", "X-Amz-Target": "AWSCognitoIdentityProviderService.InitiateAuth"})
        assert status == 200, (status, body)
        TOKEN[:] = [body["AuthenticationResult"]["AccessToken"], time.time()]
    return {"Authorization": "Bearer " + TOKEN[0]}


WORKER = {"X-PALS-Worker-Secret": ENV["PALS_WORKER_SHARED_SECRET"]}
MEMORY = []


def sample_memory():
    while True:
        process = subprocess.Popen(["docker", "exec", "pals-lt-verifier-1", "sh", "-c",
            "while :; do while read k v; do [ $k = anon ] && echo $v; done < /sys/fs/cgroup/memory.stat; sleep 0.5; done"], stdout=subprocess.PIPE, text=True)
        for line in process.stdout:
            MEMORY.append((time.time(), int(line)))
        time.sleep(2)


def logs(since, container):
    done = subprocess.run(["docker", "logs", "--since", str(int(since)), container], capture_output=True, text=True)
    return done.stdout + done.stderr


BEGAN = time.time()


def events():
    return (re.findall(r"lean_proof_trace status=(\w+) elapsed_ms=(\d+)", logs(BEGAN, "pals-lt-verifier-1")),
            re.findall(r"proof_trace_collection status=(.*)", logs(BEGAN, "pals-lt-reconciler-1")))


def statement(src):
    match = re.search(r"^(theorem|lemma)\b.*?(?=:=\s*by\b)", src, re.M | re.S)
    return (match.group(0) if match else src)[:19000]


def walk(nodes):
    for node in nodes:
        yield node
        yield from walk(node["children"])


def run(case):
    result = {"name": case["name"], "set": case["set"], "file": case["file"], "lines": case["src"].count("\n")}
    start = time.time()
    # Local throwaway DB only: the free plan allows 3 proofs in a lifetime.
    subprocess.run(["docker", "exec", "pals-lt-postgres-1", "sh", "-c",
        "psql -U $POSTGRES_USER -d $POSTGRES_DB -qc 'set session_replication_role=replica' -c 'delete from pals_billing.billing_quota_reservations'"], check=True, capture_output=True)
    status, chat = http("POST", API + "/v1/chats", None, user())
    assert status == 201, ("chat", status, chat)
    status, job = http("POST", API + "/v1/proof-jobs", {"chat_id": chat["id"], "theorem_statement": statement(case["src"])},
                       {**user(), "Idempotency-Key": uuid.uuid4().hex})
    assert status == 201, ("job", status, job)
    job_id, claim, candidate, code = job["id"], str(uuid.uuid4()), str(uuid.uuid4()), case["src"]
    result.update(job_id=job_id, chat_id=chat["id"])
    status, body = http("POST", f"{API}/v1/internal/proof-jobs/{job_id}/generation-claims",
                        {"claim_id": claim, "required_lease_ms": 3_600_000}, WORKER)
    assert status == 200, ("claim", status, body)
    status, body = http("POST", f"{API}/v1/internal/proof-jobs/{job_id}/worker-updates",
                        {"state": "compiling", "claim_id": claim, "diagnostics": [], "result_artifact_uri": None,
                         "lean_code": None, "context": {"schema_version": "pals.proof-status-context.v1", "stage": "compiling", "target_declaration": TARGET(code).as_dict(), "repairs_used": 0, "max_repair_attempts": 1, "verification_elapsed_ms": 0,
                         "attempt_evidence": {"attempt": 1, "phase": "compile", "checkpoint_status": "published", "repair_route": None, "diagnostics": [],
                             "verification": {"success": False, "diagnostics": [], "elapsed_ms": 0},
                             "generated": {"lean_code": code, "model": "local-harness", "provider": "local-harness", "elapsed_ms": 0,
                                           "draft": None, "sketch": None, "stage_diagnostics": []}}}}, WORKER)
    assert status == 200, ("generating", status, body)
    before = events()
    submitted = time.time()
    status, body = http("POST", f"{API}/v1/internal/proof-jobs/{job_id}/verification-candidates",
        {"schema_version": "pals.proof-verification-candidate.v1", "candidate_id": candidate, "claim_id": claim,
         "lean_code": code, "lean_sha256": sha(code.encode()), "result_artifact_uri": f"s3://pals-local-artifacts/proof-jobs/{job_id}/result.lean"}, WORKER)
    if status not in (200, 201, 202):
        return {**result, "outcome": "candidate_rejected", "detail": body}
    while True:
        status, current = http("GET", f"{API}/v1/proof-jobs/{job_id}", None, user())
        if current["state"] != "compiling":
            break
        status, work = http("GET", f"{API}/v1/internal/proof-jobs/{job_id}/worker-input", None, WORKER)
        if "failed" in str(work.get("verification_candidate_state")):
            return {**result, "outcome": "lean_failed", "detail": work.get("diagnostics")}
        if time.time() - submitted > 320:
            return {**result, "outcome": "verify_timeout", "detail": work}
        time.sleep(0.5)
    result["compile_s"] = round(time.time() - submitted, 1)
    if current["state"] != "semantic_review":
        return {**result, "outcome": "lean_failed", "state": current["state"], "detail": current.get("diagnostics")}
    status, review_input = http("GET", f"{API}/v1/internal/proof-jobs/{job_id}/worker-input", None, WORKER)
    target = TARGET(code).as_dict()
    evidence = {"schema_version": "pals.proof-semantic-review.v2", "candidate_id": candidate, "generator_session_id": claim,
        "lean_sha256": sha(code.encode()), "target_declaration": target,
        "review_input_sha256": canon({"theorem_statement": current["theorem_statement"], "formal_statement": None,
                                      "target_declaration": target, "lean_sha256": sha(code.encode())}),
        "reviewer": {"provider": "local-harness", "model": "none", "session_id": str(uuid.uuid4())},
        "decision": "approved", "rationale": "Local proof-trace harness: no model review."}
    status, body = http("POST", f"{API}/v1/internal/proof-jobs/{job_id}/semantic-reviews",
                        {**evidence, "evidence_sha256": canon(evidence)}, WORKER)
    if status != 200:
        return {**result, "outcome": "review_rejected", "detail": body}
    # Capture runs beside the answer: wait until the verifier reports how the extraction ended.
    # The collector's log line has no job id, so success is read from this job's own trace.
    waited = time.time()
    while True:
        status, trace = http("GET", f"{API}/v1/proof-jobs/{job_id}/proof-trace?language=ja", None, user())
        found, collected = (new[len(old):] for new, old in zip(events(), before))
        if status == 200 or any(not c.startswith("stored") for c in collected) or time.time() - waited > 200:
            break
        time.sleep(1)
    result.update(extract=found[-1][0] if found else None, extract_ms=int(found[-1][1]) if found else None,
                  attempts=[s for s, _ in found], capture_s=round(time.time() - waited, 1),
                  collected=collected[-1].strip() if collected else None, get_ja=status,
                  peak_mb=max((m for t, m in MEMORY if t >= submitted), default=0) // 2**20)
    if status != 200:
        return {**result, "outcome": "no_trace", "detail": trace.get("error", trace) if trace else None}
    en_status, english = http("GET", f"{API}/v1/proof-jobs/{job_id}/proof-trace?language=en", None, user())
    _, again = http("GET", f"{API}/v1/proof-jobs/{job_id}/proof-trace?language=ja", None, user())
    steps = list(walk(trace["steps"]))
    result.update(get_en=en_status, reload_same=again == trace, lang=trace["language"], steps=len(steps),
                  opaque=sum(s["detail_status"] == "opaque" for s in steps),
                  opaque_kinds=[s["kind"] for s in steps if s["detail_status"] == "opaque"],
                  exposition=trace["exposition_status"], bytes=len(json.dumps(trace, ensure_ascii=False).encode()))
    (OUT / "docs" / f"{case['name']}.json").write_text(json.dumps({"ja": trace, "en": english}, ensure_ascii=False))
    strict = en_status == 200 and trace["language"] == "ja" and again == trace
    return {**result, "outcome": "ok", "strict_ok": strict, "total_s": round(time.time() - start, 1)}


from app.domain.lean_target import extract_single_target_declaration as TARGET  # noqa: E402

threading.Thread(target=sample_memory, daemon=True).start()
results = OUT / "results.jsonl"
done = {json.loads(l)["name"] for l in results.read_text().splitlines()} if results.exists() else set()
for case in CASES:
    if case["name"] in done:
        continue
    try:
        row = run(case)
    except Exception as error:
        row = {"name": case["name"], "set": case["set"], "outcome": "harness_error", "detail": repr(error)[:500]}
    with results.open("a") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(row["name"], row["outcome"], row.get("compile_s"), row.get("extract_ms"), row.get("opaque"), row.get("steps"), flush=True)
