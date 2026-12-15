# 旧NAT GatewayとNAT用の固定IPを削除した（2026-12-14）

- 指標: 費用
- 仮説: 2026-12-09のNATインスタンス化のあとも残していたNAT Gateway（1日約1.49ドル）を消すと、固定費が下がる。
- 変更: 18:19〜18:21 JSTに、NAT Gateway `nat-0badee31aec8815f6`と固定IPを削除した。pals-infra#529のブランチから、マージ前に適用した。適用前のplanは削除2件だけだった。固定IPは、AWSの反映遅れで削除ツールの解放が失敗し、`release-address`で解放した。#529はそのあとmainへマージした（17873ec）。
- 測定の条件: profile `pals-prod-member`の読み取りと公開URLの応答確認。5分おきの監視を18:22から7回。
- 結果:
  - 18:22〜18:37の4回は異常なし（NATインスタンスの状態ok、alarmなし、SSM Online、サイトとAPIは200）。
  - 18:43〜18:54の3回は、監視していたMacの回線断で取得できなかった。
  - 20:2xに確認し直した。インスタンスとシステムの状態ok、alarmなし、SSM Online、サイトとAPIは200。NetworkOutは18:33から20:13まで10分ごとの全区間で記録があり、StatusCheckFailedの最大は0。
  - SQSのproof-jobs-dlqは削除前から3件で、増えていない。proof-jobsとproof-requestsは0件。
  - pals-infra main（17873ec）から、`private_egress_mode=nat_instance_only`の設定でplanを実行し、変更0件を確認した。
- 判断: 削除を完了とする。戻すには、設定を`nat_instance_standby`にしてNAT Gatewayを作り直す（固定IPは別のものになる）。
- 費用: 削減額は未測定。2026-12-14の測定では、NAT Gatewayは1日約1.49ドルだった。
- 限界・未確認: Stripeは本番に鍵がなく、有料プランも準備中のため、外向き通信を確認していない。課金を有効にするときに確認する。
- 次にやること: 数日後にCost Explorerで削減額を測る。pals#582の残り（使わなくなった`nat_gateway`経路の定義の整理）を片付ける。
- 出典: pals-infra#529、pals#582、[AWS費用の測定](2026-12-14-aws-cost-after-nat-instance.md)。監視ログは`~/pals-release-archive/nat-gateway-delete/observe.log`（repoには入れていない）。台帳の行は`2026-12-14-nat-gateway-delete`。
