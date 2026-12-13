# seq45の切替が2回止まった原因（2026-12-13）

- 指標: 時間、成功率
- 仮説: 切替が止まる原因は製品コードではなく、人が組み立てる入力と手順、実行環境の違いにある。
- 変更: pals-api#177、pals-infra#523、pals#637（候補の固定）。pals-infra#524（占有の解放の修正）。
- 測定の条件: MacBookからの手作業実行、2026-12-12 22時〜12-13 1時台（JST）。1回の観測で、比較対象は無い。
- 結果: 切替は未完了。本番はseq44のまま稼働し、停止は起きていない。

| 止まった段 | 原因 | 本番への影響 | 検出の位置 |
|---|---|---|---|
| receipts | VPNのTLS検査で証明書の検証に失敗 | なし | 配置 |
| observe | 前版の入力を写した観測テンプレートがseq43を指していた | なし | 配置 |
| candidateのimage取得 | 回線の時間切れとみられる（未確認） | なし | 署名前 |
| final plan | `cycle`ディレクトリが無い | なし | 切替直前 |
| pre-acceptance | build時だけ`DOCKER_HOST`を指定し、buildの記録が別のbuilder名になった | なし | 切替の最初 |
| preflight（drain） | 観測テンプレートの修正漏れで、実行ファイルの置き場が前々版のまま | 停止なし。占有が残った | 切替の確認 |
| owner解放 | 解放側の段の一覧に`preflight-record`と`rehearsal-record`が無い | 占有が残った | 復旧 |

- 判断: 同じ失敗を早く見つける検査を足す。
  - 切替と同じ環境（`env -i`）で`local-qualification.py --verify-existing`を通す。4回目の切替では、この段は通った。
  - 観測した実行ファイルのハッシュが前版のinfra commitと一致するかを配置中に確かめる。4回目の観測に当てると不一致を検出した。本番の次の試行では未確認。
- 費用: 実モデルは累計約US$0.19。出典はローカル認定の予算台帳の`all_lane_cost_microusd`（189035）で、[品質台帳](../../quality-ledger/README.md)の行は無い。追加のクラウド費用は未集計。
- 限界・未確認: 上の2つの検査と入力の生成は`~/pals-release-archive/seq45-run/`にあり、repoとCIに入っていない。作業時間の内訳は集計していない。
- 次にやること: 入力の生成と実行を1コマンドにしてrepoへ入れ、CIで試す。切替と同じ環境の事前検査を署名の前に置く。
- 出典: pals-infra#523・#524、pals-api#177、pals#637、各runの`run-journal.jsonl`と`state/cycle-1/journal.jsonl`。
