# 内部ネットワークでWeb切替の観測を開始できなかった（2026-12-10）

- 仮説。既存レシピで作ったCaddyなら、利用者側を模したHTTP観測まで進められる。
- 条件。OrbStackのLinux ARM64で、前の試験と同じWebイメージ2版を使用。Caddyの公開ポートはホストのループバックに限定した。
- 結果。Caddyは起動した。内部ブリッジ上でホスト側の公開ポートを読めず、2.627秒で `caddy_port_unreadable`。切替前に停止したため、通し試験は0/1件。試験用コンテナ2本とネットワークの削除を確認した。
- 判断。Caddyのコンテナ内からHTTPを観測する。アプリのネットワークと観測経路を同じ隔離環境に置く。
- 出典。[#592](https://github.com/AtsushiHosaka/pals/issues/592) · 台帳 `2026-12-10-web-rollout-internal-bridge`
