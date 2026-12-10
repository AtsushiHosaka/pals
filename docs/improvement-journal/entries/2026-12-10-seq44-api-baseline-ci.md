# seq44 APIの基準CI（2026-12-10）

稼働中のAPIにPR用の回帰起動だけを加え、接続プール変更前の所要時間を測った。対象は `e521733`。既存のMac miniで実PostgreSQL 16とTLSを使う必須回帰を1回実行し、開始から完了まで197秒で成功した。

この値を同じレビュー用ブランチ上の候補と比較する。キュー待ち、本番切替、モデル利用料は測定の対象外。関連台帳は `2026-12-10-seq44-api-latest-baseline-pr-ci`。[基準CI](https://github.com/AtsushiHosaka/pals-api/actions/runs/48526566137)
