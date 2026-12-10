# 固定SSM文書の生成元との差を検出（2026-12-10）

## 仮説

AWS互換へ修正した文書を、同じ生成元から再現できるか確認する。

## 条件と結果

候補 `a2b3199` のMac mini必須回帰1件が、固定文書の生成元との差で失敗した。生成元を修正して本番登録済みのJSONを再現し、修正後のMac mini回帰で通過した。

## 判断と費用

修正後の生成元を採用した。 AWSやCIの費用は未計測。

台帳は `2026-12-10-seq43alpha-catalog-render-drift`。[実行記録](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48565407888/job/149219054512) [修正後のMac mini回帰](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48568305625/job/149229268579)
