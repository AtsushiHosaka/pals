# 固定操作の本番登録と回帰（2026-12-10）

本番のSystems Managerに29件の固定操作を登録した。初回は17件が登録され、12件はパラメーターの正規表現にある反復回数がAWSの上限を超えて拒否された。各入力の許可文字と長さの上限を保つ書き方に直し、Goで140個の正規表現と修正箇所14個の境界値を検証した。登録済み18件に変更がない計画を作り、拒否された12件だけを追加した。以前に登録した1件を含め、30件すべてで版番号1とAWSのSHA-256を照合した。[Systems Managerのパラメーター検証](https://docs.aws.amazon.com/ja_jp/systems-manager/latest/userguide/documents-syntax-data-elements-parameters.html) [Goの反復回数の上限](https://go.dev/src/regexp/syntax/doc.go)

本番の観測用Lambdaを内部ロールに限定して公開し、コードのハッシュを照合した。存在しない候補を指定すると固定版が拒否した。ホスト操作と署名は発生していない。

Mac miniの回帰で、固定文書の生成元が修正前のままのため失敗した。生成元を修正して実際の本番登録済み文書と一致することを確認した。後続の回帰では切替スクリプトの分割元の更新漏れが見つかった。分割元を修正して既存の生成物の一致テストを通した。[固定文書生成の失敗](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48565407888/job/149219054512) [切替スクリプト生成の失敗](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48566637571/job/149223482555)

受入専用アカウントの無料枠を公開APIから読もうとしたが、HTTP 403で止まった。拒否元は未確認。両試行で専用セッションの失効とアカウントの無効状態を確認した。証明リクエストの送信と課金権限の変更は発生していない。
