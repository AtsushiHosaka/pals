# NATインスタンス化のあとのAWS費用を確かめた（2026-12-14）

- 指標: 費用
- 仮説: 2026-12-09のNATインスタンス化で、固定費が下がっている。
- 変更: 無し。測定のみ。
- 測定の条件: Cost Explorerの`UnblendedCost`（税込）。12月は13日までの推定値。
- 結果: 11月は427.4ドル。12月1〜13日は177.2ドル。平常日の1日あたりは、切り替え前（12/02〜08）が約12.4ドル、切り替え後（12/10〜12）が約12.9ドル。
- 内訳: NATインスタンス（t4g.micro）が1日約0.26ドル増え、戻し先に残したNAT Gateway（1日約1.49ドル）が課金され続けている。
- 判断: まだ下がっていない。旧NAT Gatewayと固定IPの削除で下がる見込み。削除はオーナーの承認を待つ。
- 限界・未確認: 削除後の金額は推定で、未測定。
- 出典: 本番アカウント（profile `pals-prod-member`）のCost Explorer。`get-cost-and-usage`、`UnblendedCost`、期間2026-11-01〜12-14（終了日は含まない）の月次・`SERVICE`別と、2026-12-01〜12-14の日次・`USAGE_TYPE`別。平常日の値は日次の合計の平均。応答は`~/pals-release-archive/seq45-run/aws-cost/`に保存した（repoには入れていない）。NAT Gatewayの有無は`describe-nat-gateways`。台帳の行は`2026-12-14-aws-cost-after-nat-instance`。
