# Leanの証明説明に使う数学用語

PALSの証明トレースに、数学的な性質42件と、定理や推論規則の表示名69件を追加した。既存の入力用辞書と識別子の別名表は、従来どおり入力の解釈やLeanの識別子の補正に使う。証明の説明には、Leanが実際に参照した宣言の完全名、定義元のライブラリ、明示引数を使う。英語を生成し、日本語の用語も辞書に記録した。

用語を追加するときは、固定版Leanで宣言名と定義元を確認し、定理の仮定と結論に合う表現を登録する。たとえば `Set.image_inter` は単射のもとで共通部分の像と像の共通部分の等号を示し、`Set.image_inter_subset` は一方向の包含を示す。Stacksのタグ付き出典は、実際に使う宣言にタグが付いている場合に記録する。[Mathlibの定義](https://github.com/leanprover-community/mathlib4/blob/8b62164d808cd0f23b7d8cc28190a6c1a1bb483a/Mathlib/Data/Set/Image.lean#L251) · [Stacks 00EF](https://stacks.math.columbia.edu/tag/00EF)

## 実際の出力

- 集合像の証明で `exact hf images` から “By injectivity of f, we obtain x = z from f x = f z.” と生成した。対応するLeanの行は、JSONの `sourceSpan` で参照できる。
- 微分の平均値の定理では、`a < b`、閉区間での連続性、開区間での微分可能性が冒頭と適用箇所に出た。適用した宣言は `exists_deriv_eq_slope`。[Mathlibの定理](https://github.com/leanprover-community/mathlib4/blob/8b62164d808cd0f23b7d8cc28190a6c1a1bb483a/Mathlib/Analysis/Calculus/Deriv/MeanValue.lean#L152)
- StacksCoreの素スペクトルの例では、`PrimeSpectrum.connectedSpace_iff_isIdempotentElem` を “connectedness of the prime spectrum via idempotents” と表示し、00EFへのリンクをJSONに記録した。[Stacks 00EF](https://stacks.math.columbia.edu/tag/00EF)
- 既存の奇数べきの証明では、場合分けの仮定 `0 ≤ x` と `x < 0` を別々に示した。場合分け後の目標を記録できた箇所も、タクティクの推論を説明しきれていない場合は `opaque` のままにした。

## 検証結果

固定した環境は[初回検証](proof-trace-artifact-benchmark-2026-12-06.md)と同じ。既存10題を再実行し、前回のJSONと原文・手順ID・UTF-8バイト範囲が一致した。平均値の定理、手書きの集合像の証明、StacksCoreの素スペクトルの定理も実Leanで検証し、計13題でJSONを生成した。モデルは呼び出していない。

| 入力 | 題数 | 手順数 | 辞書の表示名が出た手順 | 局所仮定と目標を取得した手順 | `opaque` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mathlibの再実行 | 9 | 260 | 54 | 21 | 144 |
| StacksCoreの再実行 | 1 | 3 | 3 | 0 | 0 |
| Mathlibの追加例 | 2 | 14 | 5 | 3 | 3 |
| StacksCoreの追加例 | 1 | 1 | 1 | 0 | 0 |

`opaque` は説明に不足がある出力手順を指す。たとえば圏論の例は可換四角形を英文で述べられるようになったが、合成の等式変形5手順はすべて `opaque`。量化や複合命題の内側にある用語にもLeanの表記が残る。Webへの組み込みとStacksFrontierでは未検証。

実Leanを含む関連テスト40件、Ruff、mypyを通過した。配布用wheelからもLean抽出器と辞書を読み込み、単射の説明を生成できた。
