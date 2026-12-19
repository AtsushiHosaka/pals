# Live release acceptance runner

> 2026-12-19 以降（[#450](https://github.com/AtsushiHosaka/pals/issues/450)）、この runner は旧経路のものです。新しいリリース経路の条件ではありません。[今の条件](release-reliability-policy.md)

`pals-scripts/release-acceptance.py run` is an executable qualification step for the Lean-to-answer journey. It does not accept a caller-written `passed: true`, health result, screenshot, or old receipt as acceptance. The versioned release controller must execute it directly and require exit zero. The deterministic CI job tests the gate's contracts; that CI success is **not** live E2E success. Existing deployments and GitHub branch rules are unchanged by this implementation.

The trusted boundary is the controlled release runner, its reviewed code/dependencies, independently pinned signing public key, reviewed private contract, and approved Docker endpoints. Its state directory must be writable only by that runner. This does not defend against an administrator replacing the interpreter, dependencies, browser, Docker daemon, contract, or evidence directory. Do not import uploaded acceptance JSON into this boundary.

## What the runner observes

1. Verify the exact signed target manifest and independent DER/SPKI public-key pin, validity window, sources, and immutable image digests.
2. Read the six known application containers and image metadata through the pinned Docker contexts. Compare actual images, source labels, runtime configuration labels, exact environment hashes, and API manifest binding. Check the same state again after capture.
3. Reuse one authenticated browser context, seeded from a private session-storage file. Navigate to one explicitly supplied existing chat. Observe the selected request through real API GETs until `answered`. The request **and** formal job must have been created after all candidate containers started. An old saved answer cannot qualify a new candidate.
4. Require a verified job, matching Lean source hash, completed explanation, and a unique final conclusion. The stored answer must contain the complete overview, section summaries, and conclusion. Check model, reasoning setting, and output language.
5. Read the saved answer through both direct GET and chat history. Compare the actual visible answer's ordered prose/math semantics with that saved source, then reload the chat and compare all of them again. Math is read once through the renderer's accessible source and must have a visible KaTeX counterpart; duplicated HTML/MathML text is not used.
6. Hash the JavaScript/CSS actually returned to the browser and independently read those exact files from the pinned Web container. This binds the serving Web assets, not merely an unrelated container's image label.

No proof/chat/billing write or automatic model submission is allowed. Normal passive `POST /v1/product-events` to the exact API origin is counted separately. The implemented refresh policy permits only one exact normal-app, nonrotating Cognito refresh per ephemeral context after the read-only policy guard succeeds; auth origin configuration alone grants no permission. The observer also aborts (never sends) `POST` requests whose raw URL is exactly `${web_origin}/cdn-cgi/rum` or `${web_origin}/cdn-cgi/rum?`, recording them separately as `suppressed_cloudflare_rum_posts`; this does not exempt application writes, proof checks, or charges. All other nonread browser writes fail the run. **On 2026-11-14 the owner separately approved live use of this path for seq30 only; see [the decision](https://github.com/AtsushiHosaka/pals/issues/386#issuecomment-6872609209).** Existing account/session authorization and paid-evaluation limits still apply.

The runner records only hashes, bounded statuses, timings, configuration/release identity, and observed asset paths. It does not save questions, answers, Lean text, tokens, session contents, screenshots, traces, or raw container environments. The contract/session/evidence still belong outside Git and require modes 0600/0700.

## Dedicated account billing diagnostic

Run `pals-scripts/release-billing-preflight-browser.sh < reviewed-input.json` on the reviewed runner during an explicitly approved dedicated-session window. The issuer remains responsible for supplying and revoking the session. The diagnostic uses the signed-in production Web app's Projects page and observes its own billing summary request to the public API. The browser allows that single bearer-authenticated GET, its CORS preflight, and the Web assets that load the page. It aborts application writes, auth requests, redirects on the API fetch, and all other requests at the page route. It leaves the session file untouched.

Use a private JSON file containing `schema_version` set to `pals.release-billing-browser-preflight.v1`, `session_path`, `web_root`, `timeout_ms` (2000–60000), the issuer's exact `user_pool_id` and `client_id`, the independently reviewed SHA-256 of the dedicated Cognito subject as `expected_subject_sha256`, and the currently deployed release's reviewed digest as `expected_manifest_sha256`. Use the reviewed Web dependency tree for `web_root`. The diagnostic only seeds the fresh access and ID tokens and their session selectors.

The single output record contains HTTP statuses, fixed refusal codes, manifest-match and CORS indicators, edge-header and challenge indicators, and whether active free quota is available. No raw headers, response bodies, account identifiers or credentials are emitted. `ready` means the browser observed an exact deployed API response with at least one free request remaining. The regular release acceptance still submits and follows its separately authorized post-activation request.

## Contract and invocation

Required dependencies: Python 3.10+, OpenSSL, read-only access through approved Docker contexts, Node 20.9+, and an existing Web dependency tree containing Playwright/Chromium, unified, remark-parse, and remark-math. The production refresh policy additionally requires existing boto3/botocore dependencies in the same frozen Python interpreter. No package, application, database, browser account, or fixture is provisioned by the runner. Missing dependencies produce a failed gate.

The private contract has exactly these fields:

| Field | Meaning |
| --- | --- |
| `schema_version` | `pals.release-acceptance.v1` |
| `phase`, `target` | `pre_release`/`post_deployment`; `staging`/`production`. Pre-release must target staging. |
| `manifest` | Absolute `path`, exact `sha256`, `signature_path`, `public_key_path` (DER), independent `public_key_spki_sha256`. |
| `runtime` | Exactly `api`, `reconciler`, `web`, `proof`, `assessment`, `verifier`. Each specifies `container`, `config_sha256`, `environment_sha256`, plus either Docker `context`/`endpoint_sha256` or the fixed `ssm` binding below. |
| `runner_sha256` | Output of the `fingerprint` command; binds the acceptance Python/browser scripts, shared post-request browser helper, and Cognito policy guard. |
| `web_root` | Existing Web dependency directory; never install a substitute/shim to obtain PASS. |
| `web_origin`, `api_origin` | Exact HTTPS origins. HTTP is allowed only for loopback staging. Credentials/query/fragment are rejected. |
| `auth_origin` | Exact approved HTTPS auth origin, or null to disallow auth POSTs. A verified nonrotating refresh policy is additionally required. |
| `request` | Existing canonical UUID `id` and `chat_id` (both may be null for a frozen post-deployment scenario); `generation_model`, `reasoning_effort`, `output_language`, `required_conclusion_text` and `required_conclusion_math` arrays. At least one unique conclusion fragment is required. |
| `timeout_seconds`, `max_age_seconds` | Bounded observation timeout (30–1800 seconds) and accepted-evidence age (1–3600 seconds). |

`endpoint_sha256` hashes sorted compact JSON of Docker context `Endpoints`. `environment_sha256` hashes sorted compact JSON of the container's sorted `Config.Env` array. Compute these from reviewed target configuration; never copy an unexpected live value into the contract merely to make the gate pass. Configuration labels follow the existing native owner contract. The native controller's admission, mount, TLS, and isolation checks remain mandatory; this runner does not replace them.

SSM-only hosts use `ssm: {profile: "pals-prod-member", region: "ap-northeast-1", account_id: "<exact 12 digits>", instance_id: "<exact instance>"}` instead of Docker context fields. The runner verifies the actual STS account against both contract and signed manifest. It sends only the reviewed fixed read-only observer through `AWS-RunShellScript` and consumes its exact successful invocation/instance result. Full Docker configuration/environment is processed **only on the observed host**; SSM output contains fixed metadata and hashes, never credentials, arbitrary labels, raw environment, or error/traceback contents. Web asset observations return hashes only. This transport changes no service, port, IAM role, queue message, or application data; SSM command history is an ordinary operational side effect. Actual AWS permission/delivery remains unverified until the real authorized observation succeeds.

For automated production acceptance, set the reviewed named workload profile and add `expected_caller_arn` to every SSM binding. Use the full `arn:aws:sts::<account>:assumed-role/<role>/<session>` including the fixed session name, with the same profile, region, account and caller ARN across all six roles. Set `auth_origin` to `https://cognito-idp.ap-northeast-1.amazonaws.com`. SSM observation and the Cognito guard check the exact AWS caller before using their service APIs. The browser passes only the public profile/ARN descriptor to the guard. Configure the reviewed profile under the runner's home directory. Review the effective permissions separately; the fixed SSM request sent by this runner does not restrict which scripts the IAM role can run.

The private session format is `{"schema_version":"pals.acceptance-session.v1","origin":"<web_origin>","session_storage":{"<existing-app-key>":"<value>"}}`. Provision it through the approved test login, never by requesting a password/token in chat or extracting credentials through an unrelated browser-control tool. Credentials stay in that file and browser memory.

2026-11-14のオーナー承認によるseq30限定の例外として、主担当が現在ログイン済みのChromeで、独立レビュー済みのスクリプトを実行してローカルJSONを書き出してよい。対象は`https://palschat.site`のセッションだけとし、直ちに0700の専用ディレクトリへ移し、JSONファイルの権限を0600にして元のダウンロードを削除する。認証情報をチャット・ログへ出さず、更新トークンやIdPへの呼び出しは使用しない。他のサイト・アカウントやseq31以降への包括承認ではない。判断の記録は[pals#386](https://github.com/AtsushiHosaka/pals/issues/386#issuecomment-6870774340)にある。

```sh
python3 pals-scripts/release-acceptance.py fingerprint
python3 pals-scripts/release-acceptance.py precheck \
  --contract /absolute/private/contract.json \
  --contract-sha256 "$frozen_contract_sha256" \
  --candidate-sha256 "$signed_manifest_sha256"
python3 pals-scripts/release-acceptance.py run \
  --contract /absolute/private/contract.json \
  --session /absolute/private/session.json \
  --state-dir /absolute/private/runner-state
```

For post-deployment capture, a separately authorized test submission may create the request **after** activation. Supply its actual IDs using `--request-id <uuid> --chat-id <uuid>`; the frozen scenario's model/language/conclusion remains unchanged. Both overrides are required together and are rejected for pre-release. The journal records an effective-contract hash binding those IDs; `status` must receive the same overrides. This avoids pre-freezing fictitious future IDs and prevents a different request from reusing an accepted result. The capture itself never creates that request.

When invoking submission and observation separately from cutover, run `precheck` after confirming cutover and before the test submission. It freshly verifies the signed candidate and six runtime roles against the exact production contract, returning `runtime_verified` with both hashes. Supply the same frozen contract and candidate hashes to `release-post-request.py`. Reuse the native cycle ID and protected post-request journal when resuming. Then supply the returned request and chat IDs to `run`. The precheck creates no acceptance journal record. A successful `run` records `accepted` after observing the completed, persisted and rendered proof and its history after reload.

The API must return server-owned `X-PALS-Release-Manifest-SHA256` on the observed GETs, matching the contract's manifest. Web must expose `[data-proof-request-id="<id>"] [data-proof-answer]` around only the actual answer body. Old images lacking these bindings cannot qualify and need the corresponding API/Web changes.

Use separate private contracts and state directories for staging and production. Each contract pins that environment's actual signed runtime manifest. The release controller must independently require identical approved image/source tuples between staging and production; different database targets/admissions can require different target manifests. A caller-supplied target label is not proof of environment isolation.

Each invocation appends `running` before checking prerequisites, followed by `accepted` or `failed`. A crash leaves `running` and blocks qualification. The latest failed/incomplete attempt blocks an earlier green result. `status` checks the protected journal's latest matching, fresh result; it does not re-observe the runtime and must not replace direct capture at promotion. Changes to any fingerprinted script or the contract invalidate earlier status evidence. Cleanup and owner release remain independent of this gate.

## Post-deployment request submission

`pals-scripts/release-post-request.py` is the release cycle's `post-request` command. Its command line uses a live adapter by default; tests still inject a transport through `main()`. The transport, browser helper, and read-only Cognito guard are versioned files beside the runner, referenced from the entry script as literals joined to `HERE` so the release plan can freeze them by hash. The acceptance `runner_fingerprint()` additionally binds the shared browser helper and Cognito guard; the release plan independently freezes the transport.

**Credential holder: `release-post-request-browser.cjs`.**

- It reads the same private session file as the observer (regular file, owner-only `0600`, one link) and never writes it.
- It seeds one browser context, loads `web_origin`, and takes the first eligible bearer the product sends on a `GET` to `api_origin` for `/v1/chats`, `/v1/projects` or `/v1/auth/me`. Under the production refresh policy, the access token must match the seeded issuer, subject and client and remain valid for at least 180 seconds; expired or mismatched tokens are ignored. It refuses (`conflicting_bearers_observed`) if a different eligible bearer was seen on `api_origin` before capture. Then it closes the browser.
- The seeded page may read `web_origin` and `api_origin`, send passive `POST /v1/product-events`, and, only after the policy guard succeeds, forward one exact normal-app Cognito refresh. The observer uses the same guard and refresh restriction. The guard freshly reads STS and `DescribeUserPoolClient` under the contract's consistent production SSM account/region, requires a public client with rotation absent or disabled and `ALLOW_REFRESH_TOKEN_AUTH`, and emits no credentials. The request must be `POST /` to the exact regional Cognito origin, with target `InitiateAuth`, flow `REFRESH_TOKEN_AUTH`, matching client/refresh token, and only the matching optional device key (or the SDK's null device key when none is stored). It follows no redirect and writes no replacement session file. Other auth flows and origins are aborted. Each restarted helper/context has its own one-refresh bound; this is not one auth call for the entire release. **The owner separately approved this operational path for seq30 only on 2026-11-14; later releases still require authorization.** See [the approval boundary and evidence](seq30-session-renewal-2026-11-14.md).
- It serves only these calls on `api_origin`: `POST /v1/chats`, `GET /v1/chats/{id}`, `GET|POST /v1/chats/{id}/proof-requests`, `GET /v1/proof-requests/{id}`, `POST /v1/billing/token-quotes`. HTTPS only, no redirect is followed, every call has a deadline. The bearer and session contents stay in that process.
- Its environment is an allow-list: `PATH`, `HOME`, `TMPDIR`, `LANG`, `LC_ALL`, `LC_CTYPE`. An inherited `PLAYWRIGHT_BROWSERS_PATH` is ignored. If `web_root/node_modules/playwright-core/.local-browsers` exists, that browser is used; otherwise Playwright's default cache under `HOME`.

**Policy: `release-post-request-transport.py`.**

- Before the paid call it reads the chat and its request list. These reads prove the account, the chat and `X-PALS-Release-Manifest-SHA256 == manifest.sha256`.
- A request already in the run's dedicated chat is adopted. Otherwise the create is sent once per process with the journal's key in the body field `idempotency_key` (the product's own contract).
- Free calls (chat creation, the reads and the quote) are retried on a lost reply, 5xx, 408 or 429 with a bounded backoff. `_free()` makes at most five attempts per call (sleeps of 1, 2, 4 and 8 seconds between them). It also stops retrying when `--wait-seconds` has passed since that call's own start, but only between attempts: the clock is read after an attempt returns, before the next sleep. `--wait-seconds` is therefore not a wall-clock limit. An attempt that has started is not cut short by it. One attempt can take up to 45 seconds for the call (`call_seconds` 30 plus 15 for the reply channel) and, when a new helper must start, up to 105 more (`start_seconds` 90 plus 15). A call with all five attempts can run about 765 seconds (5 × 150 + 15 of sleeps), plus up to 10 seconds per helper shutdown in `close()`. Each free call (chat creation, each read, the quote) has its own window, so a command's total time is the sum over its calls and is not bounded by `--wait-seconds`. Set a controller deadline from these figures, not from `--wait-seconds`. A retried chat creation can only leave an empty orphan chat, and a chat already recorded in the journal is reused. A helper that exits or times out is replaced by a new one with its own reply channel. 401/403 and a wrong release header are fatal. The create is never retried.
- A 4xx create reply is a definitive rejection, except 408, 421, 425 and 499 (`AMBIGUOUS_4XX` in `create_request()`). Those four do not prove the server refused the command before it created anything, so they are treated like a lost reply: unresolved, and a paid request may exist. A lost reply, timeout, 5xx or 3xx is unresolved: the adapter observes the chat and does not send the create again in that process. A later invocation observes first and sends the same key only when the chat is still empty; the API replays that key before it looks at the quote.

**Token quote.** An account on a token plan (plus, pro, research, or a complimentary token month) must quote before a create. The scenario may carry the optional integer member `max_utilization_tokens` (1 to 1,500,000, the API's own bound; the owner chooses the value and there is no default). The schema string stays `pals.post-request-scenario.v1`, and the member is covered by `--scenario-sha256` and the journal's payload hash. When it is present, every invocation that will send the create first posts `{action: "create", chat_id, request_id: null, request: <create body>, max_utilization_tokens}` to `/v1/billing/token-quotes`, as the web client does, and adds the returned `quote_id` to the create. Quotes are free and single use. When it is absent, no quote is requested; a token-plan account is then refused with `scenario_requires_max_utilization_tokens` and nothing is created. Set the member only for a token-plan account. For an account without one the quote fails with `quote_failed_http_503:token_accounting_unavailable` (or `quote_rejected_http_409:token_plan_required` when the global flag is on) and nothing is created.

**Refusals to know.**

| Code | Meaning |
| --- | --- |
| `public_api_not_candidate` on the create reply | The reply lacked the candidate's release header. The request may already exist and will bill once. The run refuses; a rerun adopts it if the reads are bound to the candidate. |
| `create_rejected_http_409:idempotency_conflict` | A request with this key exists with another body or chat. Reconcile manually; do not rerun with a new cycle id to get past it. |
| `create_rejected_http_429:*`, `quote_rejected_http_429:*` | The account's request limits apply to the acceptance request too. Nothing was created. |
| `quote_rejected_http_4xx:*`, `quote_unresolved`, `quote_response_invalid` | The quote failed before the paid call. Nothing was created. |
| `create_unresolved_not_observed` | The create's outcome is unknown and the chat still looks empty. Rerun the same cycle; it observes first. |

Refusals are fixed codes, an HTTP status and at most the API's bounded `error.code`. Statements, tokens, session contents and response text are not printed, journaled or raised.

`python3 pals-scripts/tests/test_release_post_request_transport.py` runs the real adapter, helper and CLI against a loopback TLS server with a stub browser package. It proves the wire policy and the helper's own capture and routing rules against that stub. Real Chromium capture and route filtering, seeding a real session, the production API's replay, quote and release header, and the first real submission remain NOT VERIFIED until a production run.

## Verification boundary

Run `bash pals-scripts/tests/release-acceptance.sh` for deterministic contract/signature regressions. These tests include real local OpenSSL signing/verification and real failure when live dependencies are absent. Markdown/browser boundaries in unit tests are isolated explicitly; they do not claim actual service or UI acceptance. A real staging/prod run remains NOT VERIFIED until approved contexts, session, signed target, and a fresh proof fixture exist and the live command exits zero.

With an approved existing Web dependency tree, `PALS_ACCEPTANCE_WEB_ROOT=/absolute/web node --test pals-scripts/tests/release-acceptance-render.test.cjs` also checks the extractor in real Chromium against offline prose/KaTeX fixtures, including absent/hidden conclusions and invisible formulas. It starts one task-owned browser and closes it; it makes no network or model call. This verifies extraction behavior, not the application, saved production data, or a staging/prod journey.
