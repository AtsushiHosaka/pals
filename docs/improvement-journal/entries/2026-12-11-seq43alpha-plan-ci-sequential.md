# 計画テスト6ファイルの直列実行（2026-12-11）

## 仮説

時間の長い独立した6ファイルを特定し、同じソースで配列を変える前の時間を測る。

## 条件と結果

以前のMac mini CIは全体544秒、計画工程272秒だった。そこから選んだ6ファイルをローカルで直列に実行し、164件が通過した。実行回数はこの条件で1回。6ファイル全体は270.067秒だった。

## 判断と費用

並列化前の比較値として採用する。実Mac CIとローカルの所要時間は直接比較しない。CIの費用は未計測。

台帳は `2026-12-11-seq43alpha-plan-ci-sequential`。[比較記録](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7592188818) [変更前のMac mini CI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48581123455)
