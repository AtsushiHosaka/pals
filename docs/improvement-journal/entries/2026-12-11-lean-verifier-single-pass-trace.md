# Lean検証と同時に証明トレースを採取する試験

2026年12月11日、親リポジトリのmain `77c4f12` が指すAgent `24706fa` を確認した。通常の説明生成は検証済みのLeanコードをモデルに渡す。静的翻訳のドラフト #179 は、検証後に同じソースを精緻化してトレースを取る。[通常の説明生成](https://github.com/AtsushiHosaka/pals-agent/blob/24706fa6baabe63c8362941a0a1f02b361f50cd9/pals_agent/_worker/explanation_jobs.py#L240-L261) [静的翻訳のドラフト](https://github.com/AtsushiHosaka/pals-agent/blob/8380329c844854ac38d03a8b113e1752ad19b3b2/pals_agent/nested_proof_explanation.py#L888-L938)

ローカルのLean 4.32.0-rc1と固定Mathlibで、精緻化した同じ状態から監査用の `.olean` と説明用JSONを出した。複素解析と連立方程式の2題で、候補の精緻化は各1回だった。両方の `.olean` がAgentの独立監査に合格し、Pythonはプロセス起動を禁止した状態で英文を出した。複素解析の英文は、既存の抽出器で取得した全文と一致した。誤った証明を与えた場合は `.olean` とJSONの両方が出なかった。

複素解析の例は、既存の抽出器と同時採取版の両方で `Expr.appArg!` のPANICを標準エラーに出した。両者とも終了コードは0だった。今回の結果は監査と説明生成が同じ精緻化を使えることを示す。抽出器の例外が検証結果に波及しないことは、統合時に別途確認する。

統合する場合は、隔離検証器で確定した候補の精緻化状態から必要な情報を抽出する。同じ環境から監査用 `.olean` を出し、独立監査の成功後にだけトレースを保存する。原文ハッシュ、対象定理、使用プロファイル、ソース範囲を紐付ける。インポートの最適化でヘッダーが変わる場合は、実際に検証したソースと表示する原文の位置を照合する。今回の試験範囲はローカルの抽出と独立監査で、HTTPや本番の配備経路は含めていない。[検証と監査](https://github.com/AtsushiHosaka/pals-agent/blob/24706fa6baabe63c8362941a0a1f02b361f50cd9/pals_agent/lean.py#L351-L424) [統合Issue](https://github.com/AtsushiHosaka/pals/issues/574)
