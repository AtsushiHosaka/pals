# post-requestがトークンプランの無いアカウントで失敗しないようにする（2026-12-12）

## 仮説と原因

seq44の切替後、post-requestが `quote_rejected_http_409:token_plan_required` で失敗した。受入契約は `max_utilization_tokens` を必須にしているが、受入ユーザーはトークンプランではなかった。この拒否のときだけ見積もりなしで作成すれば通ると考えた。

## 結果

pals#633。post-requestの2ファイル66件が通過。実APIでは未確認で、次のリリースのpost-requestで確かめる。
