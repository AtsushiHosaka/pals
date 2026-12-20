# Release reliability contract

Claude、Codex、人の共通の規則。2026-12-19 にオーナーがリリース経路の簡素化（案A、[#450](https://github.com/AtsushiHosaka/pals/issues/450)）を承認した。この文書には今の手順だけを書く。以前の経緯と旧経路の条件は[書き換え前の版](https://github.com/AtsushiHosaka/pals/blob/5a95b4c/docs/release-reliability-policy.md)にある。文書の規則は、未実装の自動化があることを意味しない。

## 新経路の状態（2026-12-19）

新経路は `pals-infra` の `scripts/deploy.py` と `host/private-runtime/apply.py`。手順の詳細と `deploy.json` の形は `pals-infra/host/private-runtime/README.md`。**本番のリリースと復旧は新経路を使う。**

2026-12-19 に、内容を変えないリリース（`pals@b4ef2b5`）と両 host の再起動で確かめた（[記録](improvement-journal/entries/2026-12-19-release-route-first-run.md)、[#450](https://github.com/AtsushiHosaka/pals/issues/450)）。両 host の起動 unit は `apply` の unit に入れ替え、control role の読み取り権限も適用した。

残っていること（[#450](https://github.com/AtsushiHosaka/pals/issues/450)）:

- 復旧の alarm（`terraform/runtime-liveness` と `runtime_liveness.py`）は旧 unit を見ている。どちらも未適用。適用する前に `apply` の unit へ直す。
- 新経路は DB schema と verifier image の変更を扱わない。旧経路のコードは、この扱いを決めるまで残す。

本番への適用は、オーナーの承認を取ってから行う。

## 守ること

- 本番への適用は、オーナーの承認がある場合だけ行う。
- 起動する版は、署名（KMS と固定した公開鍵）、manifest と config の hash、image digest を照合し、最新の DB admission と一致するものだけにする。署名の24時間期限は admission にだけ適用する（#557 の道具を host に入れた後。それまでは起動も期限切れを拒否する）。
- DB admission は、書き込み元を止め、`pals_*` の DB session がないことを確認して行う。署名・admission・認可・識別の検査は回避しない。
- 切り替え前に drain する。worker と API には SIGTERM だけを送り、強制停止しない。
- receipt が出る前の失敗は、DB が admit している版を自動で作り直す。admission の後は旧版に戻さず、前へ直す。SSM command の結果が不明なとき（drain を含む）は何も起動しない。
- container の隔離、firewall、health 確認を省略しない。
- データを壊さない。DB、volume を消さない。
- 秘密は host 上と非公開の設定だけに置き、Git、Issue、ログ、SSM の出力に出さない。
- 回答・保存・再読み込みを本番で確かめるまで、完了としない（`deployed_unverified`）。
- 利用停止は15分以内を受け入れ条件とする。停止中の 5xx 通知は許容する。通知や alarm を無期限に止めない。

## リリース前

- 変更ごとに、Issue、repository、開始 revision、期待する利用者の結果、影響する契約、失敗と復旧の場合を決める。不具合は、壊れた revision で失敗する回帰テストを先に書く。
- 変えた挙動に応じた検査（unit、型、build、repository 間の契約、実 DB の統合、host の道具）を通す。mock だけの結果は、実 DB・provider・Lean・browser の確認として扱わない。欠落・skip・古い結果は PASS にせず、`BLOCKED` か `NOT VERIFIED` と書く。
- リリース対象は `pals` の1 commit。`deploy.py` は、その commit の `repository-safety` と `release-acceptance-contracts`、変わる image の repository の `api-regression`・`web-regression`・`agent-regression` の成功を確認する。
- `deploy.py` の全コマンドは、pals-infra の checkout が clean で HEAD が push 済みであることを要求する。リリースと `--resume` は、その HEAD の `release-cycle-regression`・`release-e2e`・`release-host-harness`・`private-runtime-trust-tables` の成功も確認する。`--restart` は CI を確認しない。実行する HEAD はレビュー済みの commit にする。
- 対象を変えたら最初からやり直す。配備を妨げない変更は次の回に回す。
- 有料の評価は既存の承認と上限の範囲で行う。`make release-local-qualify` は任意の確認手段で、リリースの条件ではない（使う場合は[ローカル受入の規則](local-release-qualification.md)に従う）。

## リリース手順

先に全部のログイン（AWS SSO、`gh`）を確かめる。pals-infra の checkout で実行し、`deploy.json` の `parent_repo` には変更のない pals を指定する。image の publish 設定は、`publish.configs` に role（api / web / worker）ごとに書く。

```sh
python3 scripts/deploy.py --config deploy.json <pals の commit> --dry-run
python3 scripts/deploy.py --config deploy.json <pals の commit>
```

順序は次のとおり。実行中の SSM command がないことを確認（残っていれば始めない）→ 稼働中の版の `apply.py check`（admission の gate を通ること）→ 変わった api / web / worker の image を publish → KMS で署名 → 両 host へ配置して pull → 新しい版の `apply.py check` → 実行元から公開 URL に届くことを確認（接続できない場合と 403 は停止、pals-infra#565）→ ALB から外して drain → 起動 unit と書き込み元を停止 → `pals_*` の DB session がないことを確認 → DB admission → `apply`（control、compute、reconciler。worker が drain 中なら最大6回やり直す）→ health → ALB 登録 → 公開 URL。停止した起動 unit は有効のままで、次の起動時に動く。終了時の状態は `deployed_unverified`。続けて画面で回答・保存・再読み込みを確かめる。

この経路が扱うのは api / web / worker の image の更新と、host の道具が許可する flag だけ。DB schema の変更と verifier image の変更は扱わない。新しい pals-agent commit は、先に `compute_runtime.py` の pin を host に配る。

## 失敗したときと復旧

| 失敗した場所 | `deploy.py` の動き | 次の操作 |
| --- | --- | --- |
| ALB から外す前 | 停止する。本番は変わらない | 直して再実行 |
| ALB の解除、drain、DB session の確認、admission の拒否 | DB が admit している版を作り直して ALB に登録する | 直して再実行 |
| SSM command の結果が不明（送信、確認、timeout。drain を含む） | 何も起動しない。サイトは停止したまま | command の終了を待って `--restart` |
| admission の後 | 旧版に戻さない | 直して `--restart` |
| 版の作り直しに失敗 | 報告する | 直して `--restart` |

- 停止、再起動、期限切れからの復旧は `deploy.py --config deploy.json --restart`（host 上では `apply.py apply`）。DB が admit している版を作り直すので、admission が commit したかどうかによらず使える。何度実行してもよい。
- `--resume <manifest sha>` は、配置済みでまだ admit されていない版にだけ使う。稼働中の版が admission の gate を通り、署名から24時間以内の場合に限る。
- 戻すときは、前の commit をもう一度リリースする（新しい連番になる）。DB schema が同じで、ECR に image が残る間に限る。
- owner lock と SSM の台帳はない。**本番を操作する担当は同時に1人（1チャット）**とし、リリースの Issue に書く。交代は引き継ぎを記録してから行う。引き継ぎがない場合は、利用者が指名した人が、実行中の SSM command がないことを読み取りで確認してから引き継ぐ。
- 他の担当の CI run と本番の操作には触らない。release の道具（`pals-infra` の deploy・apply・host の program、`pals-scripts/release-*`）と親の submodule 参照は、担当の承認なしに変えない。
- ゲートや `apply` が拒否したら、その操作を保留し、原因の再現、修正、隔離環境での再検証まで進める。受け入れ条件や承認済みの上限を変えるには、利用者への影響を示してオーナーの承認を得る。

## 受入と報告

| 状態 | 言ってよい条件 |
| --- | --- |
| source準備 | 署名、配置、`apply.py check` が済んだ |
| 本番切替済み未検証（`deployed_unverified`） | 本番の入口と実行環境を新しい版へ切り替えた |
| 本番受入済み（`accepted`） | 実際に配備した版への新しい依頼で、Lean 検証と解説が終端まで進み、保存、画面の表示、再読み込み後の履歴を確認した |
| 後処理完了 | 一時的に作ったものが残っていない |

- merge、publish、admission、起動、health、テスト件数、過去の受領記録だけでは完了としない。「リリース完了」は、本番受入済みと後処理完了がそろったときだけ書く。
- 本番受入は、承認されたログイン済みのアカウントで行う。応答がない場合は同じ依頼の観測を回復し、有料の依頼を重ねて送らない。
- 受入が済むまで、関係のない次のリリースに進まない。
- 失敗の記録には、工程、失敗コード、SSM command ID、manifest sha、再開方法を残す。例外の本文、path、token、利用者の内容は書かない。利用者がキャプチャを求めた場合は、秘密が写っていないことを確かめて添付する。

## 旧経路

`make release-source-checks`、`release-qualify`、`release-cycle`（`pals-infra/scripts/release-cycle.py`）と、rehearsal、capture、owner、台帳の仕組みは、**新経路の最初の1回の成功と host の再起動試験まで残す**。どちらも新経路の必須条件ではない。旧経路を使う場合は、そのコードが課す条件に従う（[書き換え前の版](https://github.com/AtsushiHosaka/pals/blob/5a95b4c/docs/release-reliability-policy.md)）。コピーや書き換えをした driver は使わない。release-cycle が owner を保持している間は、`deploy.py` を実行しない。削除は別の PR で行う。

## 運用（リリース以外も含む）

- 通信の一時失敗、token の期限切れ、provider・queue の失敗、worker の終了、host の再起動の後の復旧を仕様に含める。同じ依頼の観測を回復し、account の分離、下書き、冪等性、課金、終端状態を守る。
- 依頼の受付から終端までを、秘密と利用者の内容を含まない記録で追う。health と回答品質は別の指標とする。
- 自前ランナーの release 用（`pals-release`）と PR 用（`pals-pr`）を分ける。release の検査を `pals-pr` に置かない。release の CI や切り替えの実行中はランナーと OrbStack を止めない。取り消してよい run は自分が起動したものだけ。追加は [`pals-scripts/ci-runner-add.sh`](../pals-scripts/ci-runner-add.sh)。
- リリースごとに、本番の統合先（`AGENTS.md`、記録がなければ `main`）から `release/seqNN` を必ず切る。候補の commit を固定して push し、その commit で重い CI を通す。開発は `main` で続ける。別の staging・統合 branch は作らない。本番受入と後処理の後24時間以内に merge commit で `main` へ入れ（force push はしない）、`main` に入ってからリリースを閉じる。
- 新しい PR の base は原則 `main`。積みは深さ2まで。PR は作成から7日以内にマージか close する（超える理由は Issue に日付つきで書く）。
- [`pals-scripts/pr-weekly-review.sh`](../pals-scripts/pr-weekly-review.sh) で毎週月曜に open PR を確認し、未解決の PR は担当がその日にオーナーへ報告する。
