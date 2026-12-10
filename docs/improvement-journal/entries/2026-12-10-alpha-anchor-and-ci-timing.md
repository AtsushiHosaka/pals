# 計画テストの短縮と現行イメージの照合（2026-12-10）

## Mac miniの計画テスト

計画テストを独立した実行単位に分けて並列化した。同じMac miniの回帰ジョブで、並列化前の候補 `3486d6a` は319秒、並列化を含む候補 `5b2aa80` は269秒だった。計画工程が50秒短くなった。候補間にはほかの差分もあるため、並列化だけの効果と、本番リリース全体の短縮幅は未測定。[並列化前のCI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48553184536) [並列化を含むCI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48555672888)

後続の候補 `90b017a` では、回帰ジョブの途中でGitHubとランナーの通信が途絶えた。GitHubのログで切断を確認した。切断の原因と、そのジョブの計画工程の結果は確認できていない。[切断したジョブ](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48557998233/job/149192689726)

## 現行のアプリを引き継ぐ準備

稼働中のAPIが示すマニフェストのハッシュと、署名を検証した前任マニフェストのハッシュが一致した。前任のAPI、Web、証明ワーカー、検証器の4イメージはいずれも本番レジストリに存在した。seq43αにはこの4イメージを引き継ぐ。

前任マニフェスト、公開鍵、発行記録など10ファイルをMac miniの配備専用VMに配置した。配置後に10件のハッシュが一致し、配備ユーザーに読み取りだけが許可されていることを確認した。資格情報は転送していない。配備制御リポジトリの `main` に、PR経由の変更とGitHub Actionsの必須検査を設定し、設定を読み戻した。本番切替と製品機能の受入は未実施。[稼働中イメージの照合](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7587837771) [配備制御のPR](https://github.com/AtsushiHosaka/pals-release-ops/pull/6)

本番で固定の稼働観測を署名する専用KMS鍵を1本作成し、公開鍵の種別と照合値を確認した。既存のマニフェスト署名鍵はそのまま使う。AWSの公表料金ではKMS鍵は月額1米ドルで、呼び出しは別料金。本番での観測署名は未実施。[AWS KMS料金](https://aws.amazon.com/kms/pricing/)
