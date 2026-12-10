# seq44 API接続プール候補のCI（2026-12-10）

稼働中のAPIを起点に、レビュー済みの接続プール変更だけを3ファイルへ反映した。Mac miniで同じ必須回帰を `bb2c682` に対して1回実行し、実PostgreSQL 16とTLSを使うジョブが191秒で成功した。

候補はレビューと本番受入へ進める。基準との差6秒は各1回の測定なので、変更によるCI短縮とは判断しない。キュー待ち、本番の停止時間、モデル利用料は測定の対象外。関連台帳は `2026-12-10-seq44-api-pool-pr-ci`。[候補PR](https://github.com/AtsushiHosaka/pals-api/pull/171) [実行ログ](https://github.com/AtsushiHosaka/pals-api/actions/runs/48526893395)
