# 最終コードでWeb切替と復旧を再確認（2026-12-10）

- 条件。前の試験と同じローカルイメージで最終コードを実行した。Web旧版 `sha256:bedf5c9f87675d00657dc599afc5ac53459fa53d429460a0616a67e2242b0a7b`、新版 `sha256:065e6a60fc57d3d54f6a35e32071797306f9397882a54f7f0de5e02f3aa0cd41`、Caddy `sha256:22f44db9ad0316ed375c5d1ed63830ef76907093ba1e2a5d27c5bfa03ab8a537`。いずれもローカルDockerのイメージID。
- 結果。1回中1回成功。サンプル62/62件がHTTP 200、接続失敗0件。観測した応答は旧版36件、新版26件。最大サンプリング間隔161 ms。新版の応答とアセット確認まで1.273秒、復旧確認まで2.100秒。旧版を停止した後に、旧アセット22件の実バイトを確認した。コンテナ4本とネットワーク1つを削除した。
- 計測の範囲。両時刻はCaddy操作開始から応答とアセットの確認までで、Docker経由の観測時間を含む。本番の稼働率やブラウザー受入は未測定。
- 再実行。 `pals-scripts/application-web-rehearsal.py` に上のIDを `--previous-image`、`--candidate-image`、`--caddy-image` で渡す。
- 出典。[#592](https://github.com/AtsushiHosaka/pals/issues/592) · 台帳 `2026-12-10-web-rollout-repeat`
