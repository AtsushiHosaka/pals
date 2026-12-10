# Web切替試験でCaddyが起動しなかった（2026-12-10）

- 仮説。既存のPALS Webイメージ2版を内部ネットワークで起動し、Caddyで切替できる。
- 条件。OrbStackのLinux ARM64。Webは `44ffa8f` と `1a4318d`、Caddyはローカルの `caddy:2`。
- 結果。1回中0回。2.566秒で `rehearsal_container_drift`。子プロセスを確認すると、Caddyバイナリに付いたファイル権限により、権限を削ったコンテナで実行が拒否された。試験用コンテナ2本とネットワークの削除を確認した。
- 判断。PALSの既存レシピでファイル権限を外したCaddyを使う。起動前に同じ実行権限で起動できることを確認する。
- 出典。[#592](https://github.com/AtsushiHosaka/pals/issues/592) · 台帳 `2026-12-10-web-rollout-caddy-capability`
