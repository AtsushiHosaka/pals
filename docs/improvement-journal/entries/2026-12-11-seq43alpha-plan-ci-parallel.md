# 同じ6ファイルを2つずつ並列実行（2026-12-11）

## 仮説

他のケースに影響しない3組を、最大2つずつ実行すれば同じ検査を早く終えられるか確かめる。

## 条件と結果

直列試験と同じローカル環境とケースを使い、164件が通過した。実行ファイルの一覧、必須ジョブ、スキップの扱いに変更はない。実行回数はこの条件で1回。6ファイル全体は153.833秒だった。

## 判断と費用

実Mac CIでも並列化を試す。全体と本番切替への効果は未計測。CIの費用は未計測。

台帳は `2026-12-11-seq43alpha-plan-ci-parallel`。[比較記録](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7592188818) [変更前のMac mini CI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48581123455)
