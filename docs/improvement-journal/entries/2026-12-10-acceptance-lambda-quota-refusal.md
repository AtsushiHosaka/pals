# Lambda同時実行上限11の申請がAWSで拒否（2026-12-10）

本番の実上限10を確認し、オーナーが承認した11への引き上げを1回申請した。AWSの申請APIは、既定値1,000を超える入力を求めた。上限は変更されなかった。

発行関数の処理だけを排他にする案へ進む。関連台帳は `2026-12-10-seq43alpha-issuer-quota-refusal`。[申請の承認と結果](https://github.com/AtsushiHosaka/pals/issues/612)
