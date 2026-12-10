# 切替スクリプトの分割元との差を検出（2026-12-10）

## 仮説

固定操作への切替を、既存の分割元から再現できるか確認する。

## 条件と結果

候補 `eb1b6db` のMac mini必須回帰1件が、切替スクリプトと分割元の差で失敗した。分割元を改めて同じバイト列を生成し、修正後のMac mini回帰で通過した。

## 判断と費用

分割元の修正を採用した。 AWSやCIの費用は未計測。

台帳は `2026-12-10-seq43alpha-release-step-bundle-drift`。[実行記録](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48566637571/job/149223482555) [修正後のMac mini回帰](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48568305625/job/149229268579)
