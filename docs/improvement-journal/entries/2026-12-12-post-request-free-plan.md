# post-requestがトークンプランの無いアカウントで失敗しないようにする（2026-12-12）

## 仮説と原因

seq44の切替後、post-requestが `quote_rejected_http_409:token_plan_required` で失敗した。計画の `post` ブロックから作る経路では、pals-infraの受入契約（`release_acceptance_contracts.py` の `validate_post_block`）が `max_utilization_tokens` を必須にする（親repoの検査では任意）。一方、受入ユーザーはトークンプランではなかった。この拒否のときだけ見積もりなしで作成すれば通ると考えた。

## 結果

pals#633。post-requestの2ファイル66件が通過。実APIでは未確認で、次のリリースのpost-requestで確かめる。

## 判断と費用

採用してマージした。本番での効果は次のリリースで追加測定する。追加のクラウド費用と実モデル費用は無し。作業の総時間は未計測。
