# 簡素化したリリース経路を本番で初めて使う （2026-12-19）

- 指標: 時間（本番の停止時間）と成功率（リリースと再起動からの復旧）
- 仮説: `deploy.py` と `apply.py` だけで、人の作業を挟まずにリリースでき、停止は15分以内に収まる。再起動後は起動 unit が自動で戻す。
- 変更: pals-infra#556〜#559、pals#691。内容を変えないリリース（`pals@b4ef2b5`、api / web / worker は現行と同じ image）。
- 条件: 本番、2026-12-19 21:50〜22:14 JST、各1回。停止時間は `deploy.py` の出力と5秒間隔の公開 URL の確認。

## 結果

| 試行 | 結果 | 時間 |
|---|---|---|
| リリース1回目 | 最初の確認（実行中の SSM command）で停止。`aws_call_failed:ssm_list-command-invocations`（ThrottlingException）。本番は未変更 | 約4秒 |
| リリース2回目 | `deployed_unverified`。manifest `1d70070a…` | 全体8分9秒、停止（ALB 解除〜公開 200）6分45秒 |
| 両 host の再起動 | 手を加えずに復旧 | 画面の 5xx は約45秒。回答処理の復旧まで約6分50秒 |
| 受入（ログイン済み） | Lean 検証、解説、保存、再読み込み、Lean コードの表示を確認 | 回答170秒（Lean 検証95秒、モデル60秒） |

## 失敗と未解決

- 回数制限: 30日分の履歴を毎回読んでいた。直近72時間に絞る（pals-infra#560）。2回目は AWS CLI の再試行回数を増やして実行した。
- 再起動後の初回の失敗: reconciler は `control_activation_incomplete_requires_owned_review`、compute は `initial_launch_incomplete_requires_owned_readback` で1回失敗し、60秒後の再試行で成功した。原因は未調査。この2回がなければ復旧はもっと早い。
- 回答時間: 170秒は目標（大学1年レベル10秒）を大きく超える。再起動直後で Mathlib のキャッシュが空だった可能性があるが、切り分けていない。
- queue message 1件が、約0.6秒の処理で300秒ごとに再配信されていた（21:57 投入、受信3回まで確認）。原因は未調査。
- `release/seqNN` ブランチは切っていない。

## 判断

この経路を本番のリリースと復旧に使う。旧経路の削除は、DB schema と verifier image の扱いを決めてから行う。過去の切り替えは内容と条件が違うので、停止時間を比べた改善率は出さない。
