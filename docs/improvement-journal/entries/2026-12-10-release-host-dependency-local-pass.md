# 依存ファイルの修正後にホスト試験4件が通過（2026-12-10）

転送から外していたホスト用ファイルを復元し、Infraの候補 `d1efaf6` をローカルのLinux・Dockerで試験した。両ホストで、すでにあるイメージの確認と、隔離レジストリからのイメージ取得を試し、4件すべて通った。

今回の試験はローカルのホスト手順を検証した。本番切替に要する時間とMac miniでの再実行は別に確認する。関連台帳は `2026-12-10-seq43alpha-host-dependency-local-pass`。[Infraの変更](https://github.com/AtsushiHosaka/pals-infra/pull/509)
