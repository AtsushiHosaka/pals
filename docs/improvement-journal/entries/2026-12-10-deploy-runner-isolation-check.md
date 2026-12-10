# Mac mini配備専用VMの隔離確認（2026-12-10）

専用ラベルを指定して、Mac miniの配備VMに隔離確認ジョブを1回送った。専用の非管理者アカウント、ホストのファイル非共有、承認パスの書き込み制限、静的AWS資格なしを確認した。開始から完了までは7秒だった。

この実行環境を配備専用に使う。資格取得と本番切替は別の検証とする。モデル利用なし。関連台帳は `2026-12-10-seq43alpha-prod-runner-isolation`。[成功ログ](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48526774082)
