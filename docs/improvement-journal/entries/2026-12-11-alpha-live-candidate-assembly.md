# Mac miniで署名前の候補を組み立て（2026-12-11）

## 仮説

配備専用VMが、GitHub OIDCの短命なAWS資格だけで現行イメージの候補を組み立てられるか確認する。

## 条件と結果

登録済みの専用ランナーで、本番の現行4イメージを使った候補1件の組み立てが完了した。ジョブ開始から完了まで13秒、組み立てのステップは2秒だった。個人SSOとブラウザー操作は0回だった。

## 判断と費用

修正した経路を採用する。計測は署名前の1件で、署名から本番受入までの時間は未計測。AWSサービス費用とCI費用は未計測。

台帳は `2026-12-11-seq43alpha-live-candidate-assembly`。[記録](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7590761505) [成功ジョブ](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48577705592/job/149262617569)
