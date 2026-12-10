# 配備専用VMに割り当たらなかった初回（2026-12-11）

## 仮説

保護済みワークフローが、登録済みの配備専用VMで候補を組み立てられるか確認する。

## 条件と結果

専用VMに登録されていないラベルを要求したため、最初のジョブ1件が待機した。ランナーに割り当たる前に中止した。

## 判断と費用

3つの保護済みジョブで、既存の専用ラベルを指定する。AWSサービス費用とCI費用は未計測。

台帳は `2026-12-11-seq43alpha-assembly-runner-label`。[記録](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7590761505) [初回ジョブ](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48574980826) [修正PR](https://github.com/AtsushiHosaka/pals-release-ops/pull/8)
