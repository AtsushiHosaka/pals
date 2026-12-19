# 停止・期限切れからの正規復旧: 再署名リリース（renewal）と全停止の idle 設計

状態: 設計案（実装前）。コードのパスは pals-infra 相対。追跡: pals#142（期限後の正規復旧）、pals#537（自動復旧）、pals#143（実再起動の検証）、pals#676（固定費）。
本書は署名・本番変更・SSM の許可ではない。本番への適用は release 契約（`docs/release-reliability-policy.md`、AGENTS.md）に従い、段階ごとに別に承認する。

## 1. きっかけと事実（2026-12-18）

- 12/17 に control・compute・Aurora を停止し、12/18 に起動した。サイトは 502 のまま。コンテナは `restart=no` で、起動しただけでは戻らない。
- 稼働中の署名済み manifest（seq45）の窓は 2026-12-14 00:31Z に切れていた。`recover_runtime.py` は現在の署名窓を検査し、期限切れの release を復旧に使わない（`recover_runtime.py:97-104`）。窓は最大 24 時間（`control_runtime.py:331`、`compute_runtime.py:565`）。
- seq45 と同一内容を再署名する seq46 を試した。`candidate --phase prepare` が拒否した。
  - 親の commit を変えない場合: `at_least_one_changed_role_required`（`release_prepare_binding.py:193`）。
  - 親を進めて tooling だけ変えた場合: `candidate_changes_no_image_host_prepare_would_refuse`（`release_run_candidate.py:199`）。host の `native_prepare` が image 変更 0 件を拒否するため。
- 調査の結果、壁は 2 つあり、互いに独立している。

| 壁 | 内容 | 影響する候補 |
|---|---|---|
| W1 | 同一 image・同一 source の候補（renewal）を、準備側と host の native_prepare が拒否する | 再署名のみの候補 |
| W2 | 全コンテナ停止の host を前任として扱うモードが無い。ordinary は前任が serving を要求し、forward-only は「writer だけ停止、web/caddy/verifier は稼働」を要求する | image を変える候補も含め、すべて |

W2 のため、image を 1 つ変える候補でも、全停止の host には通らない。W1 だけ直しても復旧できない。

## 2. 守る性質（変えない）

- 署名窓の 24 時間上限、旧署名・旧 manifest の期限後拒否。期限を緩めない。
- 新しい admission、image、container を、署名と所有確認なしで入れない。
- DB の admission は同一以上の `release_sequence` を受け付けない。巻き戻しを防ぐ。
- 失敗時は fail-closed。途中で止まっても、強制停止や削除をしない。
- 台帳外の SSM を送らない。

## 3. 設計

### 3.1 `profile: renewal`（W1）

既存の `profile`（`COUPON_PROFILE`、`SOFTWARE_AFTER_PROFILE`。`release_prepare_core.py:110-115`）と同じ型で、閉じた宣言として足す。

候補が renewal であるための条件（すべて必須。1つでも違えば拒否）:

- 4 role（api・web・worker・verifier）の image、source commit、verifier source・toolchain が前任と同一。
- `reviewed_paths` が空。`release_sequence == 前任 + 1`。新しい署名窓（前任より後）。
- `pals` と `pals-infra` の commit は進める（`release_host_tools_dispatch.py:46` が operators ディレクトリの再利用を拒否するため）。

変える場所（準備側。tooling だけ。host には触れない）:

- `release_prepare_core.PROFILES` に `renewal`。`plan_input_requirements.KNOWN_PROFILES` と `profile_of`（image・source・verifier が前任と同一なら renewal）。
- `release_prepare_binding.role_deltas`（`:193`）は renewal では「全 role が retained」を強制し、changed role の要求を外す。
- `release_prepare_execute.verify_unsigned`（`:150-167`）に renewal 専用の検査を足す（上の条件）。
- `release_run_candidate.need_a_changed_image`（`:218-225`）は renewal を明示的に検査する（images 全一致、`runtime_predecessor_seq` が前任）。
- `release-inputs.py`: `--expect-changed ''` を `[]` として扱う（`:238-240`）、candidate spec の `profile` を渡せるようにする（`:254`）。

host 側（署名バンドルに render される program）:

- `native_prepare.py.tmpl` の `fo_lineage_head`: renewal のときだけ `previous['release_sequence'] == derived.previous_release_sequence`（等号）にする（現行 forward-only は `<`。`render.py:77-78`、`:218-219`）。`previous_sha == RUNTIME_PREVIOUS` と `current['previous_manifest_sha256'] == PREVIOUS_MANIFEST` は残す。
- `fo_prepare_changed_images`: renewal のときだけ `not CHANGED_IMAGES`。images・sources の等価は `:188-192` が既に強制する。`render.py:253-267` の standby 特例と同じ形で書く。
- native binding に renewal を表す任意キーを足し（`binding.py:144-184`）、`derive_native_binding` と `release_gate_table` の `carried`/`INPUT_KEYS` で運ぶ。validate は「forward-only である、runtime == predecessor、images・sources・verifier が一致、sequence が前任 + 1」を要求する。
- 既存の default・forward-only・standby の render は byte 同一を保つ（golden とテストがある）。

### 3.2 全停止の idle tuple（W2）

forward-only の宣言に、閉じた任意キー `idle_tuple: all_stopped`（名称は例）を足す。ordinary と通常の forward-only は変えない。

全停止は、現行の idle（writer だけ停止）より保守的な状態で、動いているものが何も無い。緩めるのは「web・caddy・verifier が稼働」という要求だけで、次は保つ。

- 所有コンテナの ID と image が、署名済み manifest・runtime config と完全一致する（欠落・foreign・未知の container は拒否）。network の IPAM とラベル、firewall の `exact` 判定。
- DB の最新 admission が `predecessor_sha256` と一致し、operator が居ないこと。
- 書き込み者の drain: 停止済みであることを、停止時刻（`FinishedAt`）と DB の claim 読み取りで確かめる。停止から 7,200 秒の待ちは維持する。EC2 の stop/start 後の `FinishedAt` が正しく入るかは実機で未確認なので、満たせない場合は拒否のまま。

変える場所:

| 場所 | 現行の要求 | 変更 |
|---|---|---|
| `release-observe.py:637-657`（`IDLE_STATE`、`idle_predecessor_preconditions`） | control は caddy・web 稼働、api・reconciler 停止。compute は verifier 稼働、proof・assessment 停止 | `all_stopped` のとき全 role が存在して停止 |
| `fo_observe_ready.forward.inc`（`observe_current` に展開） | writer 以外が稼働、firewall exact | `all_stopped` の分岐。firewall は `exact` を要求 |
| `preflight_existing.py.tmpl:101-108`、`stage_operator.py.tmpl:101-108`（`fo_actor_running`、`fo_stage_actor_running`、`render.py:71-74`） | web・caddy が稼働 | 全 actor が停止 |
| `native_safety_restore.py:136-157`（`partial_state`、`check`） | 一部稼働を要求 | `all_stopped` を許す。`predecessor_idle_stopped_read_only_verified` は読み取りのみ |
| `drain_readback.py.tmpl:64-65`、`fo_drain_exec.forward.inc` | compute の verifier が稼働している前提で child drain | 停止中は child が存在しないことを container の状態で確認し、`docker exec` しない |
| `lifecycle.py.tmpl:63-80,129-132,156,190-206` | writer 以外が稼働、verifier へ exec | `all_stopped` の分岐を新設（今は `fo_*` 分岐が無い） |
| `release_plan_evidence.check_observation`、`release_host_tools_prepare.check_predecessor_state` | `idle_predecessor_preconditions_hold` が真 | 同じ述語を `all_stopped` 版で評価 |

`native_safety*.py` は host 上で動く非 render の program で、hash の pin が動く。`tests/test_native_release_safety.py` が 3 ファイルの定数の一致を保持している。

### 3.3 renewal と全停止の組み合わせ

seq46 のような「期限切れ・全停止・同一 image」は、`profile: renewal` と `idle_tuple: all_stopped` の両方を宣言する。2 つは別々に宣言・検証し、片方だけで他方を許さない。

その後の流れは通常の release と同じ: 署名 → host-prepare → cycle（forward-only: drain、admit、finalize、activate、health、register）→ 受入。ingress の登録については §3.4。
forward-only の補償は無い（失敗したら owner を保持し、前方修復か `release-supersede-owner.py`）。

### 3.4 ALB に停止した control が登録されたまま残る（W3、2026-12-18 の実施で判明）

host の stop/start は ALB の target を外さない。全停止の host では、target group が control を `unhealthy` で持ったままになる。forward-only の `ingress-baseline`（`release-ingress.py baseline(allow_absent_target=True)`）は「登録なし、または draining/unused」しか許さないため、3 回目の候補の cycle がここで拒否された（`forward_only_baseline_requires_no_registered_target`）。これまでの forward-only は、先に deregister 済みの前提だった。

- **変えるのは renewal だけ。** `runtime_predecessor_sha256 == predecessor_sha256` の controller だけが `allow_unhealthy_target=True` を渡し、`unhealthy` の登録を受け入れる。`healthy` と `initial`（健康になりうる）は拒否のまま。ふつうの forward-only と通常の baseline は、呼び出しも document も変わらない（テストで固定）。
- **baseline の document に、呼び出しの mode を `renewal_unhealthy_registered_target_allowed` として残す。** 観測した状態は使わない（再実行で document が変わらないため）。`deregister` は、この印がある baseline のときだけ `unhealthy` の target を外せる。印が無ければ従来どおり `healthy_target_required_to_deregister`。
- **外す理由。** 登録されたままの target は、unhealthy でも traffic から隔離されているとは限らない。登録された target が全て unhealthy のとき、ALB は fail-open（健康でなくても全 target に振り分ける）で動く。したがって candidate は、health check を通る前から、さらに通った後は `register`（light readiness の記録の後）を待たずに、request を受けうる。そこで candidate を起動する前に deregister で外し、`register` で戻す。この順序（deregister → candidate の起動 → readiness の記録 → `register`）が、「準備が整った runtime にだけ traffic を渡す」保証を renewal でも保つ。
- **PR:** pals-infra#548。rehearsal の world では、renewal の control を `unhealthy` 登録にして通す。
- **同じ教訓。** 全停止の host から始まる手順では、provider 側（ALB、alarm、IAM policy）の状態も「ふだんと違う」。設計の時点で、provider の状態を列挙して rehearsal の world に入れること（W1、W2、W3 はいずれも「前提の状態」の見落としだった）。

### 3.5 失敗した attempt の owner が、一時 policy の期限後に閉じられない（W4、2026-12-18 の実施で判明）

3 回目の cycle は `ingress-baseline` で失敗し、owner が残った。残った owner があると、後続の候補は `host-precheck` が `release_owner_present` で拒否する（署名にも進めない）。閉じる経路は次のとおり。

- `--reconcile` は終了済みの attempt に使えない（`attempt_already_concluded`）。`--refreeze` も cycle の journal ができた後は使えない。
- `release-cycle.py --supersede-owner` は、plan が凍結した tool を使い、独立確認で DB の観測（KMS と RDS を、一時 read policy 越しに読む）を行う。policy は凍結した文書の時刻で期限が来る。今回は 13:13:36Z に切れ、13:48Z の実行は host の `observer_command_failed` で止まった（host の変更はなし）。**期限内に実行する運用か、期限後の経路が要る。**
- 期限後の経路: `release-supersede-owner.py --policy-expired`（pals-infra#549、手で実行する経路のみ）。policy が無いか全 statement が期限切れで、attempt の journal に `admit` の行が無いときだけ、DB の観測を、両 host の `native-inventory`（前任の manifest）と実行中コマンドなしの確認に置き換える。admit されていない候補の attempt なので、最新の admission は前任でしかなく、DB を読まなくてよい。以降（marker、host の flock 下の rename、attempt の journal の行）は同じ。フラグが無ければ何も変わらない。
- **台帳の扱い:** この経路は controller の journal に載らない（plan が凍結した tool は旧版のため）。tool が attempt の journal に `owner_released`、`owner_superseded` の行を足し、step の ledger に `supersede:send` を残す。オーナーの記録では台帳外の出口の扱いなので、実行の都度、オーナーの許可を得る。
- **設計の教訓。** 失敗後の owner の解放は、失敗した attempt の policy 期限より後でもできる必要がある。次の契約変更の候補: 期限後の解放を controller の正規の遷移にする（plan に期限後用の command を凍結する）。

### 3.6 W4 より後の壁と、2026-12-19 の復旧

| # | 起きたこと | 対応 |
|---|---|---|
| W5 | 通知ミュートの有効化中(約 50 秒)に alarm が ALARM になり拒否 | pals-infra#550 |
| W6 | 台帳外の SSM command(apply の二重実行)で `restore-check` が拒否 | 次の attempt でやり直し |
| W7 | 開始時点で ALARM の alarm を preflight が拒否 | pals-infra#551 |
| W8 | admit 後の `activate-compute` が旧 verifier の終了コード 255 を拒否 | pals-infra#552 |
| W9 | admit 済みの attempt は、一時 policy の失効後に owner を閉じる経路がない | 手作業の経路で回避。**恒久対応は未実施** |
| W10 | 調査用の台帳外 `docker inspect` 1 件で `grant` が拒否 | pals-infra#553(その 1 件を固定した例外) |

12/19 16:25 JST に公開へ戻った。8 回目の attempt が残した状態から、正規の release controller を通さず、オーナーの承認を受けて進めた: compute の旧 verifier と network を削除 → staged の worker で起動 → `release-step.py` の reconciler / health-light / register → `release-repair.py` の grant / 復旧ユニット / verify / owner 解放 / cleanup。受入の 1 件は意味レビューで失敗し、リリースは `deployed_unverified`。画面からの別の質問 1 件は回答と再読込後の表示を確認した。

次の契約変更で扱うこと: W9 の正規の遷移、全停止・期限切れからの復旧を rehearsal に含めること、調査に使う読み取り手段を台帳の中に用意すること。

4 節の L1 の 2(`Restart=on-failure` と exit code の分離)は pals-infra#554 で実装した(host への反映は次の release から)。1(状態の publish と alarm)は未実装。

## 4. 自動復旧の層

| 層 | 内容 | 状態 |
|---|---|---|
| L1 | boot 時の recovery unit（署名窓内の stop/start を自動で戻す） | unit は設置・enable 済みの記録あり。実機の再起動は未検証（#143）。リトライと通知が無い |
| L2 | 窓切れ後の復旧 = renewal リリース（3.1・3.2） | 本書の対象 |
| L3 | 窓切れ後に、署名済み permit だけで同一構成を戻す（ARA 案、PR #434、`ADMITTED_RECOVERY_TRANSITION.md`） | 部品のみ。接続されていない（未完成） |

固定費の方針（使わない間は止める）への含意: **署名窓は 24 時間なので、24 時間を超えて止めると、起動のたびに L2（再署名リリース、実測で数時間〜）か L3 が要る。** L1 だけでは戻らない。止める運用を採るなら、L2 を 1 コマンドにするか、L3 を接続するかが前提になる。

L1 の小さな改善（`recover_runtime.py` を変えない順）:

1. 失敗の可視化: recovery unit の状態（failed/inactive/active）とコンテナの稼働数を CloudWatch へ publish する timer と alarm（`runtime_liveness.py` と同型。`/pals/prod/host` は空）。
2. `Restart=on-failure`（一時的な遅れ、control が 240 秒以上遅い・NAT や broker 未起動・Aurora 未起動のため）。拒否（窓切れ、`recovery_partial_start_requires_owned_review`、probe 残骸）では再試行しないよう、exit code を 2（拒否）と 3（一時的）に分け、unit に `RestartPreventExitStatus=2` を書く（systemd の `on-failure` は exit 2 も異常終了として再起動し、除外できるのはこの設定に列挙した code だけ。無いと窓切れの拒否が `StartLimitBurst` まで再起動される）。unit ファイルにこの行があることを確かめるテストを足す。`recover_runtime.py` の変更になるので release が要る。
3. テスト追加: 窓切れを `main()` 経由で再現し、exit 2 かつ docker・iptables の呼び出しが 0 であること。compute の unit 描画、`wait_*` の timeout、起動途中の窓切れ。

## 5. PR の分け方

| PR | 内容 | host への影響 | 備考 |
|---|---|---|---|
| 1 | `profile: renewal` の準備側（3.1 の準備側）とテスト | 無し（手元の tooling のみ） | 単独で入れても無害 |
| 2 | native binding と `native_prepare` の renewal 分岐、golden | render される host program が変わる（renewal のときだけ） | 既存出力は byte 同一 |
| 3 | `idle_tuple: all_stopped`（3.2 全体）と回帰テスト、rehearsal の新シナリオ | render と非 render の host program が変わる | 最大。独立レビュー必須 |
| 4 | L1: alarm と timer、`Restart=on-failure`、テスト | host の unit と terraform | PR 3 とは独立 |

PR 1〜3 は、親の pin PR（新しい infra commit）を経て、次の release（seq46）の tooling になる。rehearsal（Docker の 3 シナリオ）に「期限切れ・全停止・同一 image」のシナリオを足し、本番の前に通す。

## 6. 本番に触れる境界（実装とは別に承認が要る）

- 署名（KMS）、host-prepare・cycle、受入ユーザーの発行。
- 新しい image の公開（renewal では不要の見込み）。
- unit の変更（L1 の PR 4）の配備。

## 7. 代替案と、採らない理由

- web を 1 つ進める候補（A）: 全停止の壁（W2）に当たるので、単独では復旧できない。
- host の web・caddy・verifier だけを先に手で起動して、現行の idle tuple に戻す: 台帳外の操作になる。署名窓も切れているため `recover_runtime.py` も使えない。契約外。
- 期限を延ばす（窓の上限 86,400 秒の変更）: 期限を緩める変更で、対象外のまま。
- 契約外の応急起動（所有済みの既存 container を手で `docker start`）: 本書は採らない。実行するならオーナーの明示の判断が要る。

## 8. 未確認

- seq45 の schema（coupon か software か）。coupon なら `SOFTWARE_AFTER_PROFILE` と renewal が両立しない（`release_prepare_binding.py:162-164`）。
- seq45 までの worker の retained の連鎖長（`worker_chain` の hop 上限 2、pin で 6）。renewal ごとに 1 増える。
- 全停止後の実機の firewall（iptables のチェーンが再起動で失われるか）、recovery unit の状態、`FinishedAt`。
- pals-api の admission が、同一 image で sequence + 1 の manifest を受け付けるか（API の submodule は未読）。
- `real_api_check` が、全 role が同一 image の場合に通るか。
- 実機の再起動後の ALB の再 healthy、broker の起動順、`network-online.target` の待ち。
