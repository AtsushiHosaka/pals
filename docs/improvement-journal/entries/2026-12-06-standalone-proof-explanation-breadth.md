# 独立版で証明説明の不足を測る（2026-12-06）

固定13題の外でも説明が通るかを確かめるため、既存36題を独立版で再実行した。JSONは36/36題で出力し、523手順のうち100手順に説明の不足があった。前回と同じ13題では127手順の英文が両版で一致し、不足は0件だった。

StacksCoreの既存例では、自動集計が拾わない等式の反転を見つけた。Leanが実際に使った対称性を表示するように修正し、回帰テストと実StacksCoreの再実行で確認した。速度や費用は比較していない。

出典は[分野別の計測結果](../../lean-translator-benchmark-2026-12-06.md)。品質台帳のIDは `2026-12-06-lean-translator-breadth-mathlib`、`2026-12-06-lean-translator-breadth-stacks`、`2026-12-06-lean-translator-regression`。
