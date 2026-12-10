# Release reliability contract

Shared operating rules for Claude, Codex, and human contributors. Rationale and known gaps: [November 8 audit](release-reliability-audit-2026-11-08.md), [#309](https://github.com/AtsushiHosaka/pals/issues/309). These rules specify required evidence; they do not imply that missing automation already exists.

The executable paths are `make release-source-checks` (actual changed-source GitHub CI), `make release-local-qualify` (the approved real local journey), `make release-qualify` (authenticated live capture where a dedicated session exists), and `make release-cycle` (versioned native sequencing). See [the runner contract](release-acceptance-runner.md) and `pals-infra/host/private-runtime/RELEASE_CYCLE.md`. Cutover blocks without real qualification of the declared profile, exact source/image bindings and executable native recovery adapters. Passing deterministic controller/parser tests does not fill those prerequisites.

On November 9 JST, the user selected local real DB/Lean/model before release and the currently logged-in Chrome account for one production request after deployment. No AWS staging environment is required; honor the explicit US$1 model budget. The local profile retains exact API/worker images; its Web build uses the exact candidate source with declared loopback public bindings. AMD64 emulation on Apple Silicon cannot establish the observed Landlock boundary, so the closed native ARM64 verifier variant retains the exact production source archive, Dockerfile, Lean version and Mathlib manifest with actual build provenance. Its full compiler sandbox must pass a live readiness compile before a paid submission. This is not production AMD64 byte parity. Local auth/queue emulation, bootstrap DB privileges, the budget forwarding proxy and network guard are explicit boundaries. They are not evidence for production auth/network/AMD64 readiness. The controller uses `local-qualification.py --verify-existing` for fresh dependency/browser/DB reads of the fixed one-submission capture; it may not import a prior PASS value or submit a replacement job automatically. Production acceptance must separately establish the actual deployed candidate and the new authorized Chrome journey through completion, persistence and reload.

For seq30, the owner clarified on November 14 that the US$1 limit applies to local qualification; the authorized production acceptance, mean–median question and figure checks use a separate budget. Preserve the local ledger and cap. The initial three-capture limit is historical: the November 17 JST decision below supersedes it for seq30. Record production costs separately and state any incomplete usage coverage; do not automatically resubmit failed paid questions. This clarification does not change application sources, model settings or production permissions. See [the recorded decision](https://github.com/AtsushiHosaka/pals/issues/392).

## Start from observable behavior

Before implementation, record the issue, owning repository, exact starting revision, expected user outcome, affected cross-repository contracts, failure/recovery cases, and non-goals. Inspect the existing behavior rather than treating a bug report or prior completion claim as established fact. Use one release owner; give parallel agents disjoint write ownership or read-only scopes.

For a defect, write a behavioral regression that fails on the pinned bad revision and passes after repair. Review what tests assert. Mocks establish the declared boundary only; they do not establish a real provider, database, queue, compiler, browser, or deployed result.

## Evidence required for promotion

| Gate | Required evidence |
| --- | --- |
| Source and contracts | Clean task-owned source snapshot; exact parent/submodule commits; immutable image digests; schema, catalog, prompt/model/config versions; preserved existing features |
| Deterministic checks | Changed-repository unit/static/build checks, cross-repository contract tests, actual database integration where affected, host/controller/recovery suites where affected |
| Product journey | Realistic input through the production-equivalent API/queue/worker/Lean/explanation path to the expected terminal outcome; all learner-visible fields survive persistence, rendering, and reload |
| Failure and time | Required transient GET failure/reconnect, auth expiry, long-running job, timeout/cancel/redelivery, migration/recovery cases; prove no duplicate results or charges where applicable |
| Release rehearsal | Same reviewed driver and operation order as production; prerequisites before traffic removal; bounded outage; compensating action for every safe pre-admission failure; compatible post-admission forward repair |
| Production acceptance | Actual deployed digests/config; authorized bounded critical-path check; terminal result, rendered answer, and history after reload; telemetry fresh; no unresolved critical regression |

Select checks by the changed behavior and dependency boundaries; do not rerun unrelated expensive suites mechanically. Required skipped, unavailable, stale, wrong-revision, or mock-only evidence yields `BLOCKED` or `NOT VERIFIED`, never a green gate. Any approved deferral must identify the exact gap, impact, owner, expiry/resume condition, and user decision; it must not silently weaken a required check. Honor existing paid-evaluation limits and authorization for production data/lifecycle operations.

Bind evidence to the candidate actually promoted. Changing code, images, schema, prompts/model configuration, catalog, driver, or relevant runtime settings invalidates affected evidence. Keep prior failures. Accept the latest successful rerun only after addressing a failed prerequisite; never search backward past an unresolved latest failure.

## Deploy safely and distinguish outcomes

Use `prepared` → `verified` → `deployed_unverified` → `accepted`, with explicit `failed`/`blocked` states. `accepted` requires the production-acceptance evidence above. Merge, image publication, admission, startup, health, empty queues, or “preparing response” alone is insufficient. Do not close a functional issue or promote an unrelated next release while a required critical acceptance remains unresolved.

Cleanup, traffic restoration where safe, temporary-access removal, and canonical-owner release must remain possible after a failed check. Keep safety cleanup separate from functional acceptance; never retain expired privileges or deadlock the release owner to obtain an acceptance result.

Before removing traffic, verify all prerequisites and a workable recovery plan. Prefer serving capacity that remains available; if the architecture requires maintenance, declare and measure a bounded maintenance window with a useful user response. On pre-admission failure, restore and verify the exact baseline ingress/runtime where compatible. After irreversible admission, use the reviewed schema-compatible repair path. Never bypass admission, signatures, authorization, or identity checks to make health green.

Reusable release code belongs in the owning repository. Freeze the exact executing driver revision/hash and arguments, not only generated artifacts. Changing it during a cutover requires renewed affected verification; a comment claiming approval is not approval evidence.

For a planned sole-target cutover, the v2 controller requires its frozen notification-window helper and contract. It targets only the exact incident 5xx alarm, verifies the actual account/configuration and active one-time mute, and fixes an AWS-enforced expiry of at most twenty minutes (1200 s; owner decision 2026-11-25, pals#509). It retains metrics, alarm evaluation and all other alarms; no open-ended disable/re-enable is allowed. Failure attempts early cancellation. Healthy restoration may shorten the remaining tail to at most three minutes without extending the original deadline. Overrun restores notifications and fails acceptance, while compatible, independently checked recovery can continue. Local fault injection and dedicated notification probes must not manufacture production ALB failures. See [the observed causes and limits](release-5xx-cause-and-control-2026-11-09.md); code/CI success does not establish live AWS activation, expiration or notification delivery.

The owner approved up to 1,800 s for the primary candidate of the seq42 work item. The reviewed code applies it only to the candidate numbered 39 whose `previous_manifest_sha256` is the serving predecessor P's (number 38) manifest hash; it does not pin artifacts, recipes, verifiers or `schema_version`. That behavior is pals-infra#452, which is only in the stacked pals-infra branch; it applies once the pinned pals-infra contains #452, and until then the limit stays 1,200 s. The T0 final pin PR re-pins pals-infra (with #452), pals-api and Web. A standby S continues inside the window A opened; a cycle of S alone stays at 1,200 s, because a manifest with `standby_of` is outside the exception. The ordinary release checks and the recovery budget still apply. [Owner decision](https://github.com/AtsushiHosaka/pals/issues/509#issuecomment-7182144771); [P-to-39 chain](https://github.com/AtsushiHosaka/pals/issues/509#issuecomment-7208096283)

2026-11-14のオーナー承認により、seq30に限り、指定した5xxアラームの通知抑制の上限を1500秒（25分）とする。seq29の利用停止実測847秒と引き継ぎの計画を踏まえ、600秒を維持する案は今回採用しない。AWSによる期限の強制、適用前の有効状態の確認、失敗時の早期取消、生メトリクス・評価・他のアラームの維持は引き続き必須とする。利用停止15分以内という受け入れ条件は変更しない。seq31以降への包括承認ではない。判断の記録は[pals#379](https://github.com/AtsushiHosaka/pals/issues/379#issuecomment-6870562063)にある。

## 候補固定後の変更と担当（#455、#450の再発防止）

根拠は[#433の遅延分析](https://github.com/AtsushiHosaka/pals/issues/450)。ここは運用ルールの定義であり、CIやscriptによる強制は未実装である。実装済みと扱わない。安全検査・署名・認可・受入の省略は含まない。

### 候補の固定と変更

- 候補固定とは、承認された候補のリリース実行を依頼した時点で、parent・submodule・image・schema・catalog・model設定・実行driverのexact revisionを記録することをいう。
- 固定後に取り込めるのは「配備を妨げる修正」だけである。具体的には、必須checkの失敗、配備・復旧・cleanupの失敗、安全性やデータ破壊の欠陥、期限切れの再準備で、その修正がなければ候補を署名・配置・受入できない場合に限る。
- 次は取り込まない。機能追加、見た目の改善、別Issueの修正、リファクタ、ついでの整理。配備を妨げないなら次便へ回す。利用者が候補への追加を明示したときだけ例外とし、その依頼を記録に引用する。
- 候補を変えるたびに、変更前後のrevision、影響を受ける証拠（署名・転送・検査）、再実施する工程を記録する。変更した候補で無効になる証拠は、既存ルールどおり再取得する。
- 記録場所は、そのリリースのIssue（例: #433）のコメントとする。秘密・ID・利用者の内容は書かない。

候補変更の記録様式:

| 項目 | 内容 |
| --- | --- |
| 変更前→後 | 変更したrepositoryごとのcommit |
| 理由 | 妨げていた失敗（check名・run ID・診断コード）。上記の「妨げる修正」に当たる根拠 |
| 依頼者 | 変更を依頼した人、または発見した担当 |
| 担当 | 修正を書いたチャットと、取り込みを実行する実機担当のチャット |
| 無効になった証拠 | 再実施が必要な署名・転送・検査 |
| 取り込まなかったもの | 同時期に提案され、次便へ回した変更 |

### 事前 rehearsal と当日の凍結（#475、オーナー決定 2026-11-24）

根拠は、seq33〜seq40 で、gate と preflight の条件を「リリース当日に、実環境で初めて通しで運転した」ため、約5回（worker の鎖の段数、session と復旧 permit、fence と broker、sudo・SSO・IAM の窓）失敗した事実である。そのたびに infra の PR、重い CI、マージ、候補の作り直しと署名、host 準備、capture の周回が入り、capture と freeze の期限が切れた。

- 手順は「候補の下書き → rehearsal → 修正 → 署名 → 最終 plan で rehearsal → 本番」とする。下書きの段階で `make release-rehearsal DRAFT=1`（pals-infra）を回し、止まった条件を「どの条件が、どの値で」で受け取って先に直す。
- rehearsal は、本番と同じコード（preflight、gate、`release-cycle.py` の plan 検証）を実際の plan 入力で評価し、続けて `tests/rehearsal/run.sh`（ローカル Docker の2 host 模擬と stand-in cloud で、controller を全工程通す）を回す。環境の測定値（runner の canary、SSO の refresh、IAM の期限）は入力に実測値を入れる。宣言や過去の PASS では代えない。
- `release-cycle.py --apply` は、同じ plan・candidate・tooling に結び付いた rehearsal の通過記録（`--rehearsal-record`）が無ければ開始しない。記録は plan hash、candidate hash、release tooling の tree hash（scripts、owner module、workflow、rehearsal の harness）に束縛される。下書きと `--no-docker` の rehearsal は記録を作らない。署名・期限・履歴・安全検査は弱めない。
- **リリース当日にツール・CI・ランナー・gate を変えない。** 変えると tooling の hash が変わり、記録は無効になる。変えた場合は、その変更を含む最終の状態で rehearsal をやり直す（候補固定後に取り込める「配備を妨げる修正」の扱いは上の規則に従う）。
- rehearsal が見ないもの（実 AWS、実 host のOS・権限、実 provider、本番の認証・ネットワーク、受入）は、従来どおり本番の観測と受入で確認する。rehearsal の通過は本番の成功を意味しない。

### 実機操作の担当

- 実機・本番・共有リソースを操作する担当は1チャットとし、リリースのIssueに「実機担当」としてチャットのリンクを1つだけ書く。担当の交代は、元の担当が引き継ぎ記録を残してから、Issueのコメントで行う。
- 実機担当のチャットが引き継ぎ記録なしに終了した場合は、利用者（または利用者が指名した人）が、Issueのコメントで代わりの実機担当を指名する。指名の前に、前の操作がもう実行中でないこと（実行中のSSMコマンド、保持中のロックと実行権、一時権限の有無）を読み取りだけで確認し、結果をコメントに残す。実行中のSSMコマンドがなく、前の操作が終了したと確認できた場合は、ロック・実行権・一時権限が残っていても「前の操作はもう実行中でない」と扱い、指名された代わりの担当が、cleanup、一時権限の削除、canonical ownerの解放を、正規の入口（署名済みの手順と台帳）だけで行ってよい。担当は、実施前後の状態、実行したコマンドと結果、残った項目を、Issueのコメントに残す。確認できないうちは、cleanup・一時権限の削除・canonical ownerの解放を含め、実機を書き換えない。期限切れの権限を残し続けないため、確認できない状態が続くときは、その理由と次の確認時刻を同じコメントに書く。代わりの担当が決まるまで、状態は「担当不在・未検証」として記録し、受入済みとは扱わない。
- 他のチャットは、実機担当の状態を繰り返し確認しない。実機・本番への読み取りも含め、必要な情報は実機担当またはIssueの記録に依頼する。
- 並列にしてよいのは、独立した調査、source修正、回帰作成だけである。書き込む範囲を重ねない。
- 「リリース完了後に停止」のような指示は、完了まで実行を続けるという意味で、中止ではない。解釈が分かれるときは、実行を止める前に利用者へ確認する。

### 共有CIと自前ランナー

- 自前ランナーは1台で、runは直列に処理される。待ちのrunを増やす操作（再push、再実行）の前に、`gh run list`で実行中・待機中のrunとそのheadSHAを確認する。
- 取り消してよいのは、自分が起動したrunだけである。起動者、branch、headSHAを確認してから`gh run cancel`を使う。同名のcheckが別のbranchやPRにあっても取り消さない。他担当のrunは完了を待つか、そのrunを起動した担当に依頼する。
- 候補固定中、実機担当は必須checkの実行を最優先とする。他の担当は、候補の必須checkが完了するまで、自前ランナーを使うPR・pushを控える。docsだけの変更は、自前ランナーを使わない場合に限り続けてよい。
- 実機担当は、必須checkを待つ間の占有状況をリリースのIssueに書く（実行中のrun ID、待機中のrun、見込みの完了）。これが所有者表示を兼ねる。
- workflowの`concurrency`による自動のqueueや、所有者の自動表示は未実装である。必要になったら別Issueで設計する。

### 並行開発の範囲

| 区分 | 対象 | 扱い |
| --- | --- | --- |
| 並行してよい | webfront・apiの機能PR、docs、評価・台帳の記録、調査 | 候補に合流させない。mainや統合先へのマージは、必須checkが済み、実機担当の占有を妨げない時期にする |
| 触らない | release・recoveryのscript（`pals-infra/scripts/release-*`、native adapter、`pals-scripts/release-*`）、実行driver、承認済み候補の入力・hash対象 | 実機担当の承認なしに変更しない。変更が必要な欠陥は、実機担当へ「配備を妨げる修正」として依頼する |
| 触らない | 親repoのsubmodule pointer | 候補を固定した担当だけが更新する。`git add -A`を使わず、pushの前に`git diff --cached --submodule`を確認する |
| 触らない | 凍結中のworktree（`/private/tmp/pals-*`など、リリースIssueが凍結と示すもの） | 読み取りのみ。凍結の解除はリリース担当がIssueに記録する |
| 触らない | 本番・AWS・共有CIの設定、branch protection | 利用者の既存の承認の範囲に従う。実機担当だけが操作する |

### PRの積み方とmainの遅れ

- 新しいPRのbaseは原則mainとする。PRを積むのは深さ2までとし、それより深くしない。
- 本番へdeployしたcommitは、速やかにmainへ入れる。merge commitで入れ、force pushはしない。
- 統合先branchがmainと別になる場合は、期限を決めてmainへ統合し、期限をIssueに記録する。
- 使い終えた積みは、土台から順にマージするか、すぐに閉じる。放置しない。
- pals-apiとpals-webfrontの本番用ソースはmainである（[実行チェックリスト](#release-operator-checklist)の記録。web#118〜#120はmainにある）。pals-infraも、統合先とmainの乖離を同様に解消する。これは予定であり、完了を意味しない。

実測による確認は、次回以降のリリースで行う。確認する項目は、候補変更ごとの記録の有無、実機・本番操作の重複の有無、他担当のrun取消しの有無である。

## Treat recovery as a product requirement

Specify behavior after a transient network error, reconnect/focus, access-token expiry, provider/queue failure, worker exit, and host reboot. Recover observation of the same request rather than resubmitting work. Preserve account isolation, unsent drafts, idempotency, billing, and terminal-state integrity.

Deployment authorization and recovery of the exact currently admitted runtime need explicit, reviewed lifetime rules. A short-lived release signature must not leave unattended recovery dependent on an unplanned manual feature deployment. Do not broaden credential storage or enable unrestricted restart policies as a shortcut.

## Observe and close the loop

Record privacy-minimized lifecycle events correlated to release/config and request: accepted, stage transitions, terminal outcome, bounded error code, duration, and retry reason. Reconcile accepted/terminal/in-flight work and alarm on missing telemetry, old active work, stopped consumers/outboxes, and DLQ growth. Health and answer-quality metrics have separate meanings.

One attempt may have multiple observations. Preserve raw observations and count its final outcome once; retain failures and unknowns. Unit-test counts are not product success rates, and load-balancer requests are not unique users.

For an incident, restore safely, identify the failure mechanism, add a regression at the boundary that missed it, and update only the necessary code/runbook/rule. Record what was observed, what was inferred, what remains unverified, and the exact follow-up owner. Documentation changes alone do not close implementation or production-recovery work.

2026-11-16の追加承認は、seq30のローカル資格確認を既存の予算上限内で4回目に限り1回実行するものだった。根拠は[#396の判断](https://github.com/AtsushiHosaka/pals/issues/396#issuecomment-6909758854)。その1回は実行済みでacceptedとなり、台帳のリセット、上限変更、5回目以降の取得は承認に含まれない。通常の3回上限を他のリリースへ広げない。

2026-11-17 JST追記: オーナーは「何回でも許可しますよ」と回答し、seq30のローカル資格確認の回数上限を解除した。[最新の判断は#398](https://github.com/AtsushiHosaka/pals/issues/398)。同じ問題、生成モデルgpt-6.1-terra / medium、oracle、意味審査と合格条件を維持し、回数だけを理由に承認を取り直さない。上記の3回上限と第4回だけの追加承認は、それぞれ当時の判断として保持する。この例外は他のリリースへ広げない。

累積1 USDの上限は維持し、過去の未確定callも予約額で数える正規proxy、既存台帳、各期上限と履歴を保持する。reset、予算増額、健全な台帳のrolloverは許可しない。各captureは新しい専用stateと単一送信markerに固定し、不明な結果は同じIDの観測を回復して重複送信しない。次のcaptureへ進む際も同一条件、残予算、署名・freshness・実依存先・source checksを再確認し、合格前には切り替えない。正規controller、dry run直後のapply、本番での保存・描画・再読み込みの受け入れは従来どおり必要で、本番QAは#392の別予算を維持する。

## CI lanes, release branches and PR lifetime (decided 2026-11-22, [#467](https://github.com/AtsushiHosaka/pals/issues/467))

A single shared runner let release CI queue behind ordinary PR checks and stretched the #433 release. The rules below remove that contention without weakening any gate and without paid GitHub Actions.

**Two runner lanes.** Self-hosted runners run in OrbStack machines on the owner's Mac and are registered per repository ([`pals-scripts/ci-runner-add.sh`](../pals-scripts/ci-runner-add.sh) adds one; it never touches an existing runner). `pals-ci-runner` is the release machine (label `pals-release`, runners `pals-ci-{api,web,infra}-rel`); `pals-ci-runner-2` is the ordinary-PR machine (label `pals-pr`, runners `pals-ci-{api,web,infra}-pr`). Workflows select the lane with `runs-on: [self-hosted, pals-release]` or `[self-hosted, pals-pr]`. Never put release-gate jobs on `pals-pr`, and never stop, restart or reconfigure a runner or OrbStack while release CI or a cutover is running; add runners instead. The legacy `pals`-labelled runners are removed only after a release completes and every workflow uses the new labels. `pals-agent` and the parent use GitHub-hosted runners, which are free for these public repositories.

**Light on PRs, heavy once.** A pull request runs only the light `pr-light` check on `pals-pr`. The full suites (`api-regression`, `web-regression`, `release-cycle-regression`, `agent-regression`, plus the parent's release checks) run on push to `main` and `release/**`, on `pals-release` except `agent-regression`, which stays on its GitHub-hosted `ubuntu-24.04` runner. The file paths and job names that `release-source-checks.py` requires do not change, and a candidate still needs its own exact-commit result, so `make release-source-checks`, `release-qualify` and `release-cycle` are not weakened: a candidate that has no heavy result from a `release/seqNN` or `main` push is `BLOCKED`. **Pending:** the parent's `repository-safety` and `release-acceptance-contracts` currently run on `ubuntu-latest` and push only on `main` (`pals-scripts-pr.yml`); moving them to `release/**` on `pals-release` is a separate workflow change. Until it lands, a `release/seqNN` push does not produce those results and the gate stays `BLOCKED`. Likewise `require_check` in `pals-scripts/release-source-checks.py` still accepts a successful run of any event, so a parent PR run can satisfy it; until the gate records the triggering event and branch and accepts parent checks only from a `push` on `main` or `release/*`, the release owner confirms by hand that the parent results come from such a push.

**`release/seqNN` branches.** Cut `release/seqNN` from the production source branch recorded in the [release operator checklist](#release-operator-checklist), or from `main` where no alternate branch is recorded. Pin the candidate commits and push so heavy CI runs on the exact candidate. Development continues on `main` during the release. The candidate changes only through the freeze rules above. API uses protected `main` after reconciliation. Web uses protected `main`: the approved production commits (web#118–#120) are reconciled into it, it has equivalent protection, and the release operator checklist records that baseline. The former `codex/sidebar-inline-math-20261031` branch is not a source. Do not create a separate staging or integration branch, which would let the code in production diverge from `main`. After production acceptance and cleanup, merge the deployed commit into `main` within 24 hours. Resolve conflicts by merge and keep force pushes disabled. Close the release after the deployed commit reaches `main`.

**PR lifetime.** Every PR ends as merged or closed within 7 days of creation. When closing, leave the useful points in an Issue; if the work must be redone, assign an owner and open one PR against `main`. Stack at most two levels deep (a PR whose base is another open PR's branch counts as one level). Working notes go in Issues, not in PRs; do not keep long-lived drafts. A PR that must outlive 7 days needs a dated reason in its Issue.

**Weekly review.** [`pals-scripts/pr-weekly-review.sh`](../pals-scripts/pr-weekly-review.sh) lists open PRs across all PALS repositories, oldest first, and marks those older than 7 days, drafts and stacks. It reads the GitHub API only (zero cost) and writes `~/pals-pr-review/YYYY-MM-DD.md`. It runs from this Mac's cron every Monday 09:00 (`0 9 * * 1 /bin/bash $HOME/pals-pr-review/pr-weekly-review.sh`, using a copy of the script in `~/pals-pr-review/`; refresh the copy when the script changes). Whoever owns the unresolved PRs reports them to the owner the same day.
## 失敗の診断と報告の区分（#458、#450の再発防止）

### 失敗時に残す診断

失敗したリリース工程は、診断コードを後から足さなくても原因と再開点が分かるように、次の項目を残す。値はすべて閉じた語彙か固定形式の文字列とし、例外メッセージ、パス、トークン、利用者の内容は出さない。

- 失敗した工程（phase）と、外向きの失敗コード
- 非秘密の下位理由（detail）。外向きのコードが複数の原因をまとめている場合に、その内訳を示す。内訳が既知の固定コードにも例外クラス名にも当てはまらないときは `*_other` とする。
- 実行を一意に指す run ID と、署名済みジョブの SHA-256
- cleanup の状態。残骸の一覧が空なら `clean`、残りがあれば `residual`、記録から判断できなければ `unknown` とする。
- 安全な再開方法。cleanup の完了、読み取り専用の確認、新しい権限の要求、人への引き継ぎのいずれかで示す。`unknown` と表にない理由は、必ず人への引き継ぎにする。

実装は [pals-infra の診断文書](https://github.com/AtsushiHosaka/pals-infra/blob/claude/458-diagnostics/docs/release-diagnosis.md)（`scripts/release_diagnosis.py`）にある。診断が出ていても、`accepted` は常に偽のままとする。診断が出ることは、機能受入の成功ではない。

### 報告の区分

リリースの報告は、次の4つの状態を別々に書く。上の状態の証拠だけで、下の状態を名乗らない。

| 状態 | 言ってよい条件 | 必要な証拠 |
| --- | --- | --- |
| source準備 | 候補の固定、署名、配置、検査が済んだ | 候補の識別子と検査結果 |
| 本番切替済み未検証 | 本番の入口と実行環境を新しい候補へ切り替えた | 切替の記録。この時点では `deployed_unverified` |
| 本番受入済み | 本番で回答・保存・表示・再読込が確認できた | 本番受入の記録と、依頼された実画面のキャプチャ |
| 後処理完了 | 一時権限の撤去と所有者の解放が済み、残骸がない | cleanup 状態が `clean` である記録 |

- 「リリース完了」と書けるのは、本番受入済みと後処理完了の両方がそろったときだけにする。
- 報告には、現在の状態を先頭に1行で書き、続けて未完了の状態を挙げる。テスト件数、署名、配置、ローカル受入の成功は、状態の根拠として並べない。
- 利用者がキャプチャを求めた場合は、本番受入済みの報告に、実画面のキャプチャを添付する。実装の説明やテスト結果で代えない。キャプチャに秘密や利用者の内容が写っていないことを、添付する前に確かめる。
- 残り時間の見積もりは、未接続の工程がない場合に限って書く。

## Release operator checklist

- Release work runs from a clean, reviewed parent revision with its exact initialized submodules. Reuse or create an isolated source worktree when the active checkout is dirty or old; preserve its existing changes. A checkout lacking the versioned gates cannot sign, remove traffic, admit or activate a release. Read the [canonical contract](https://github.com/AtsushiHosaka/pals/blob/9f33d6b126d4994b0d2de548710b3afc498a31b1/docs/release-reliability-policy.md) and use the reviewed worktree; do not reconstruct a separate cutover driver.
- Follow this release contract. It defines required evidence; do not claim an unimplemented gate already runs.
- Review gate for the release machinery (pals-infra): a PR that changes a host program or its bytes, a plan's shape or `commands`, a binding, or the window budget table must be run through the matching heavy groups of `tests/suites.json` locally before it is offered for review (release-cycle-regression, host-harness, e2e; `nice -n 10`, one at a time). The heavy CI is skipped on pull requests and runs only after a push to main, so a red there is found too late. The reviewer approves a named head; merge only that head. A new key in a plan or binding comes with one test that runs the real `derive()` through the controller, step, native and observation checks. Record the heavy-group result in the PR together with the tested head sha; if the PR's own diff changes after that (a push other than a plain merge of main that leaves the PR's own files byte-identical), rerun the groups for the new head before it is reviewed or merged. (2026-11-26, after main went red on #352, #363 and #369.)
- Use the executable entrypoints: `make release-source-checks`, `make release-qualify`, and `make release-cycle`. The native cutover entrypoint is `pals-infra/scripts/release-cycle.py`; do not execute a copied or edited `/tmp` cutover driver as the canonical release controller. Frozen native owner adapters remain responsible for signatures, identity, admission and recovery.
- Before signing, run the release rehearsal (`make release-rehearsal` in pals-infra: preflight, gate, the controller's plan validation on the real plan input, then the local Docker two-host cycle). Order: draft candidate → rehearsal → fix → sign → rehearsal on the final plan → production. `release-cycle.py --apply` refuses without a rehearsal record bound to the plan, candidate and release tooling. Do not change tooling, CI, runner or gate on release day; if you do, rehearse again. See the policy's 「事前 rehearsal と当日の凍結」.
- Required changed-source checks are `repository-safety` and `release-acceptance-contracts` (parent), `api-regression`, `web-regression`, `release-cycle-regression`, and `agent-regression` for a changed worker or independently changed verifier. `pals-scripts/release-source-checks.py` checks the exact commit, latest result, GitHub Actions app and canonical workflow; missing/skipped/queued checks block. Unchanged source may inherit the verified predecessor; changed source cannot.
- The API production source branch is `main`. It contains the former `claude/seq28-api-response-language` branch and retains its required CI, PR-only changes and administrator enforcement. The Web production source branch is `main` (web#118–#120 are merged there; it requires `web-regression`, PR-only changes and administrator enforcement, and forbids force pushes and deletion, which is protection equivalent to the API's). The former `codex/sidebar-inline-math-20261031` branch diverged from it and is no longer the production source. Pin the actual approved source commit and current deployed manifest. A baseline or branch change requires updating this record and applying equivalent branch protection before use.
- Required checks must match the candidate's exact source, image, schema, catalog, model/config, and executing release-driver revisions. Missing, skipped, stale, or mock-only integration evidence is `BLOCKED`/`NOT VERIFIED`, never PASS. Keep unresolved failures visible.
- Verify prerequisites before traffic removal; define bounded maintenance and safe pre-admission restoration, plus compatible post-admission repair. Keep cleanup and owner release possible even when acceptance fails. Preserve signatures, admission, authorization, idempotency, and existing features.
- Keep reusable release drivers in the owning repository and freeze the code actually executing the release. Test recovery after transient network failure, auth expiry, worker exit, and release-window expiry where affected. Recover observation without duplicating paid jobs.
- Production settings, branch rules, services, IAM, test data, and paid evaluations remain subject to the user's existing authorization. A proposed policy is not permission to mutate those resources. Documentation alone does not complete the missing CI, telemetry, or recovery implementation.
- Live qualification uses the declared environment profile. The user approved local real PostgreSQL, real Lean and real provider/model before release, then one production request through the currently logged-in Chrome account. Honor the explicit US$1 model budget. Do not provision AWS staging for this decision. Run `make release-local-qualify`; the controller freshly rechecks that exact capture with `local-qualification.py --verify-existing`, preserving its one-submission marker. Application sources and API/worker images match the candidate. The local Web image may differ only by declared loopback build arguments. Apple Silicon uses the closed native ARM64 verifier variant with the exact production verifier source, Dockerfile, Lean version and Mathlib manifest; production AMD64 image parity is not claimed. Freeze actual build provenance and all local auth, queue, schema privilege, provider budget proxy and network guard boundaries. The local budget ledger is never reset, emptied or replaced by hand or by a restart; a blocked or uncertain ledger continues only through `pals-scripts/local-qualification-budget-rollover.py` with the owner's approval record bound by hash to that exact ledger, and the subject and capture record must show the rollover. Leftover non-terminal local proof work is ended only through `local-qualification-prepare.py --fail-leftover-local-jobs`, never by hand-written SQL. See [local release qualification](local-release-qualification.md). The real compiler sandbox must pass a live readiness compile before any paid submission. Local evidence does not prove production auth/network or AMD64 readiness.
- Production acceptance remains separate and must bind a new post-activation request to the actual deployed candidate, completed Lean/explanation, persisted full conclusion, rendered answer and reload/history. `status`, a prior receipt, fixture output, health or a manually supplied PASS object cannot promote a candidate. An unavailable real dependency, browser session or native recovery adapter blocks the affected gate while independent implementation continues.
- Planned maintenance uses the reviewed release-cycle v2 notification window: one exact 5xx alarm, a fixed AWS-enforced expiry of at most twenty minutes (1200 s; owner decision 2026-11-25, pals#509, raised from ten minutes because the measured traffic-removed span of a normal cycle reached 793 s), active readback before ingress removal, and early cancellation on failure. Preserve raw metrics, evaluation and other alarms; never use open-ended disable/re-enable actions. Keep fault injection on local or dedicated notification-test paths. Notification expiry must not block safe recovery. See the [cause and control record](release-5xx-cause-and-control-2026-11-09.md); source integration and live application remain separate evidence.
- The owner approved a one-time notification window of up to 1,800 s (pals#509 seq42 decision). It applies only to the candidate numbered 39 whose `previous_manifest_sha256` is the manifest hash of the serving predecessor P (number 38), and the reviewed limit checks only those two facts: it does not pin artifacts, recipes, verifiers or `schema_version`. This is the behavior of pals-infra#452, which is only in the stacked pals-infra branch; the pals-infra commit pinned by this checkout still uses the older product-scoped pin. The wording is therefore conditional: it holds once the pinned pals-infra contains #452, and until then the limit stays 1,200 s. The T0 final pin PR re-pins pals-infra (including #452), pals-api (main `8dc27ad`) and Web. A standby S continues inside the window A opened; a cycle of S alone stays at 1,200 s because a manifest with `standby_of` is outside the exception. The exception starts only after the ordinary release checks and recovery budget pass. See the [seq42 decision](https://github.com/AtsushiHosaka/pals/issues/509#issuecomment-7182144771) and the [P-to-39 chain decision](https://github.com/AtsushiHosaka/pals/issues/509#issuecomment-7208096283).
- Owner-approved exception (2026-11-14): seq30 alone may use a notification window of at most 1500 seconds. All other safeguards above remain required, and the user outage acceptance limit stays 15 minutes. This is not approval for seq31 or later. See the decision in [#379](https://github.com/AtsushiHosaka/pals/issues/379#issuecomment-6870562063) and the release contract above.

- 候補固定後の変更、実機操作の担当、自前ランナーの使い方、並行してよい範囲と触らない範囲は、本書の「候補固定後の変更と担当」に従う。要点: 固定後は「配備を妨げる修正」だけを記録つきで取り込む（例外: 利用者が候補への追加を明示して依頼し、その依頼を記録した場合は、妨げない変更も取り込める）。実機担当は1チャット。他担当のCI runは取り消さない。release・recoveryのscript、親のsubmodule pointer、凍結worktreeは担当の承認なしに触らない。PRは原則mainをbaseにし、積みは深さ2まで。本番へdeployしたcommitは速やかにmainへ入れる（詳細は同じ節）。

### ゲート拒否後の作業

- ゲートが拒否したら、該当する本番操作を保留する。拒否された工程を特定し、承認済みの範囲で原因の再現、修正、隔離環境での再検証まで進める。修正で解消できなければ、権限内で試せる別の手段を検証する。進捗報告やPR提出の後も、実行中の検証は結果まで確認する。
- 時間の判定で拒否されたら、工程ごとの実測値と換算の根拠を照合する。原因に応じて、時間の見積もりや切替・復旧の手順を修正する。隔離環境で時間超過を再現し、期限どおりに通知が再開することを確かめる。DB承認の前後に応じた安全な復旧と後片付けも検証する。署名に必要な復旧予算、通知抑制の期限、利用停止時間の受入条件は個別に判定する。承認済みの上限や受入条件を変える場合は、利用者への影響を示してオーナーの承認を得る。
- 候補や実行コードを変更したら、所定のレビューと再固定を行い、変更の影響を受ける検証をやり直す。必要なゲートと承認がそろったら、依頼された配備と本番受入まで正規手順で続ける。
