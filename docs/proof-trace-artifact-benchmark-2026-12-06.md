# Lean原文付き証明トレースの初回検証

[Issue #574](https://github.com/AtsushiHosaka/pals/issues/574)のローカル検証。本物のPALS Lean検証器で入力を検証してから、元のUTF-8バイト列に対応するトレースを抽出した。有料モデル呼び出しはない。実行環境はmacOSで、MathlibはLean 4.32.0-rc1とMathlib `8b62164d808c`、StacksCoreはLean 4.35.0、Mathlib `56a005855ea1`、Stacks `5ed82d14634e` を使った。

| 題材 | プロファイル | ソースを照合できた手順 | 説明に不足がある手順 |
| --- | --- | ---: | ---: |
| 相互包含への帰着を含む集合の等号 | Mathlib | 5 | 0 |
| 既存Recipeの奇数べきの狭義単調性 | Mathlib | 20 | 13 |
| 保存済み解答のスペクトルの連結性と冪等元の同値 | Mathlib | 163 | 93 |
| `mathematical-breadth-v1` の圏論 | Mathlib | 5 | 5 |
| 同セットの冪等写像による分解の一意性 | Mathlib | 19 | 15 |
| 同セットのコンパクト空間からの連続全単射 | Mathlib | 8 | 3 |
| 同セットの整関数 | Mathlib | 15 | 5 |
| `requested-math-seeds-v1` の階数と核の次元の公式 | Mathlib | 1 | 0 |
| `explanation-cover-all-lines-v1` の逆数の極限 | Mathlib | 24 | 10 |
| 代数閉体のBrauer群の補題による二元の等号 | StacksCore | 3 | 0 |

10題のJSONに、原文のSHA-256と、各手順に対応するUTF-8の範囲を確認した。表の「不足」は説明が `opaque` になった出力ノードの数。省略された内部の推論や数学的な読みやすさを評価した数ではない。圏論の例では全5手順が `opaque` で、ソースを追えるだけの状態だった。保存済みの代数幾何の例は453,296バイトのJSONになった。Webへの接続時は、利用者が証明を開いたときに取得する経路を使う。

StacksCoreの例では、適用した `BrauerGroup.eq_one_of_isAlgClosed` の所属が `StacksCore.Algebra.BrauerGroup.AlgClosed` と記録された。上流ファイルそのものを利用者の入力として渡す試験では、既存のソースポリシーが `lean.disallowed_metaprogramming` で拒否した。固定済みライブラリを読み込む方法で検証した。StacksFrontierは既存のネイティブ環境にコンパイル済みモジュールが見つからず、対象モジュールの読み込みは未成立。

手元で同じ試験を行う場合は、Agentの `pals_agent.nested_proof_explanation --format artifact` に、元のLeanファイル、対象定理の完全修飾名、固定済みLakeプロジェクトを指定する。APIの取得権限、保存済み解答との照合、画面表示、履歴の再読込は今後の接続試験で確認する。
