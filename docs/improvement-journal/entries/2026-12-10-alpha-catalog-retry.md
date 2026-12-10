# AWSが拒否した固定SSM文書を再登録（2026-12-10）

## 仮説

入力制約を保ちながら、AWSの正規表現エンジンが受け付ける形にできるか確認する。

## 条件と結果

Goで140パターンのコンパイルと修正した14パターンの境界を確認した。登録済み18件を照合して残り12件に限った計画を適用し、12件が追加された。合計30件の公開版1とSHA-256を読み戻した。

## 判断と費用

修正版を採用した。ホストでの実行と配備時間は別の試験で確認する。 AWSやCIの費用は未計測。

台帳は `2026-12-10-seq43alpha-catalog-corrected-create`。[実行記録](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7589740791) [AWSのパラメーター検証](https://docs.aws.amazon.com/ja_jp/systems-manager/latest/userguide/documents-syntax-data-elements-parameters.html) [Goの反復上限](https://go.dev/src/regexp/syntax/doc.go)
