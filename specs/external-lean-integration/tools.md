# 証明生成・Lean検証・説明を別ツールで提供する

2026-10-04。実装前のツール契約案。対象読者はPALSのAPI・agent・Web開発者。[要件](requirements.md)EXT-001〜015を具体化する。ユーザー確認済みの方針は、共通プラン・残高と、生成時の自動切替である。

## 三つの実行ツールは入力と成功条件を分ける

| ツール | 操作固有の入力 | 成功時の主な結果 | 必要scope |
|---|---|---|---|
| `pals_generate_proof` | `statement`, `assumptions`, `language` | 自然言語の証明または反証、選択経路、根拠、独立QA。正式候補を選択した場合は形式証拠も含む | generation.write |
| `pals_verify_lean` | `lean_source`, `target_declaration?`, `expected_type?`, `environment_id?` | 受理した完全な宣言型、環境、依存公理、コードhash。拒否・timeoutは理由を返す | verification.write |
| `pals_explain_lean` | `input`の一方、`language`。既存の `artifact_id`、または提出Leanと対象・環境 | 検証済みsourceに対応する自然言語の説明、source参照、説明の独立QA | explanation.write |

すべての入力・結果は閉じたJSON Schemaを持ち、不明フィールドを拒否する。IDはサーバー発行値、利用量と上限は整数とする。実行時には共通の `quote_id` と `idempotency_key` も必須にする。owner、model/provider、費用、検証済みフラグを入力させない。`language` はサーバーが公開する対応値に限定する。自由な処理指示を受ける汎用toolにまとめない。

環境を省略した場合は、公開された対応profileをquote時点で固定する。実行にはそのsnapshotを使い、現在の既定環境へ差し替えない。対象宣言は、許可された単一theorem/lemmaだけがある場合に限って抽出する。初期仕様では、対象指定があっても複数の証明宣言を拒否する。`expected_type` 省略時も完全な型と公理を検査するが、呼出し元の形式命題との一致は `not_requested` とする。Leanコードだけを渡せる操作と、別の形式命題への一致確認を両立させる。

`pals_explain_lean.input` は閉じた `oneOf` で `accepted_artifact` と `lean_source` を区別する。任意URL・内部URIや、呼出し元が主張する `verified=true` は受け付けない。

## 補助ツールで見積と保存結果を取得する

| ツール | 入力 | 出力と副作用 |
|---|---|---|
| `pals_account_summary` | なし | 実アカウントのプラン、共通残量、request/接続上限、有効な操作と自動検証の対応状況。読取りのみ |
| `pals_lean_environment` | `environment_id?` | 固定版、許可imports、形式、入出力・実行上限、policy。読取りのみ |
| `pals_quote_operation` | `action`と対応する操作入力 | `quote_id`, `request_digest`, `expires_at`, `max_utilization_tokens`, 処理上限、分岐policy。短命quoteを保存 |
| `pals_get_operation` | `operation_id` | 状態、結果、証拠、利用状態、成果物ID。読取りのみ |
| `pals_get_artifact` | `artifact_id` | 所有する保存済みコード・回答・説明と証拠。読取りのみ |

`pals_quote_operation` の `action` は `generate_proof / verify_lean / explain_lean` の閉じた型とする。`oneOf` ごとに不要フィールドを拒否し、quoteと実行の入力digestを一致させる。見積にはactionに対応するwrite scopeと有効grantを必要とする。見積ではモデル・検索・compilerを実行しない。受理前に実行上限を知るための、固定profileに基づく上限見積である。

三つの実行ツールは永続化した `operation_id` とpoll間隔をすぐ返す。実処理と精算をMCPの接続寿命へ結び付けない。再送・poll・成果物の取得は追加消費しない。成果物の取得だけで新しい説明を生成しない。

読取りには `readOnlyHint=true`、quoteと実行には `false` を付ける。quoteは `idempotentHint=false`、必須keyで同じoperationを返す実行は `true` とする。いずれも `destructiveHint=false` とし、外部通信の有無に応じたannotationsを付ける。annotationsは認可や課金の検査を置き換えない。

## 生成は対応する正式候補がある場合に自動で検証する

`pals_generate_proof` に `mode` や `verify_with_lean` を置かない。次の順序をPALS内の一つのoperationで行う。

```mermaid
flowchart TD
  I[元の命題と仮定を保存] --> P[前提整理と候補検索]
  P --> D{厳密一致と一意な正式Recipe}
  D -->|適格候補なし| N[自然言語の回答生成]
  N --> Q[最終表示本文の独立QA]
  D -->|対応を確認| V[選択Leanを変更せず検証]
  V -->|accepted| S[元の命題との意味レビュー]
  S -->|対応承認| E[検証済みsourceから説明生成]
  S -->|不一致・未完了| F
  E --> Q
  V -->|拒否・timeout・失敗| F[失敗と限定diagnostics]
  Q -->|承認| O[証拠を区別して結果保存]
  Q -->|未承認| F
```

Vector DBのスコアは候補の探索にだけ使う。既存の自動選択では、正規化OpenMathの厳密一致、一意なDraft参照、五項目のDraft v4 digest、proof method、承認済み `exact_target` alignment、toolchain、lifecycleを検査する。複数Recipeや未対応typed profileは適格候補にしない。[Recipe catalog要件](../lean-recipe-catalog/requirements.md)の制約を維持する。

自然言語をOpenMathへ変換したこと自体は、元の依頼との形式的な同値証明ではない。元の仮定・量化・結論との対応を意味レビューへ渡し、結果で形式保証とレビューを分ける。LLMが「正しい」と判断しただけで正式経路へ進めない。一致Draftだけがあっても、正式Recipeがなければ通常回答の資料である。

適格候補がない場合は、理由を記録して自然言語生成へ進む。hash不正、catalog障害、認証失敗を「候補なし」として扱わない。正式Recipeを選択した後の検証失敗は終端とし、初期仕様ではLLM修復や自然言語成功へのfallbackを行わない。

現行の通常回答経路はLeanを実行しないため、この自動分岐を新しいoperationへ実装する。既存Webの通常Sendを変更せず、新ツールと同じ専用入口をWebへ設ける。

## 結論と証拠は別の項目にする

自然言語回答は `conclusion_kind=proof / refutation / uncertain` を持つ。前提が不足する場合は `needs_input` と必要事項を返す。偽の命題に厳密な反例・反証を返せた場合も、証明できたと表示しない。`uncertain` と `needs_input` は成功精算の対象にしない。初期Recipe経路の成功は元命題の `proof` に限定する。通常生成の `refutation` はQA付きの自然言語回答であり、元命題へのaccepted証拠を形式的な反証へ転用しない。前提を補った新しい依頼は新quote/keyとし、元のoperationを変更しない。

共通状態は `queued → running → succeeded / needs_input / uncertain / rejected / timed_out / failed` とする。検証jobの `accepted` と、回答operationの `succeeded` は別の型に置く。検証拒否やtimeoutから命題の真偽を推定しない。

| 証拠項目 | 値の意味 |
|---|---|
| `assurance` | `llm_assessed` または `lean_backed`。後者も自然言語本文全体がLeanで検証済みという意味ではない |
| `lean_verification` | `not_attempted / accepted / rejected / timed_out / failed`。exact source・環境・型・公理のartifact参照と結び付ける |
| `formal_goal_match` | `matched / mismatched / not_requested`。元の自然言語の意味は含まない |
| `natural_language_alignment` | `not_checked / reviewed_match / reviewed_mismatch`。独立した意味レビューの結果 |
| `answer_qa` | `not_applicable / approved / rejected / not_completed`。対象本文hashと審査callを保持する |
| `route` | `natural_answer / recipe_verified / external_lean_verification / accepted_source_explanation`。自動生成には分岐理由も保存する |

Leanの検証成功は宣言型の範囲に限る。説明に補った中間導出までLeanが検証したと表示しない。独立QAは別のstateless呼出しであり、同じmodelを使うこともあるため「別モデルによる保証」と呼ばない。

## 説明は検証済みの正確なsourceへ結び付ける

所有するaccepted artifactなら、owner、source hash、完全な型、公理方針、環境・現policyの互換性を確認して再利用する。古い環境や失効した方針の証拠を無条件に再利用しない。コードを編集した場合は新しい提出sourceとして検証する。

提出Leanの場合は同じoperation内で検証してから説明する。検証に失敗したコードについては、限定diagnosticsを返して終了する。既存説明generatorに未検証コードをverifiedと偽って渡さない。未検証コードの読み解きは、この数学的説明ツールの初期契約に含めない。

説明の各source参照はline rangeとexcerptを保存コードへ完全一致させる。独立reviewerは元の型・仮定・実際のproofと説明本文を照合し、source hashと最終本文hashに結び付く承認を保存する。元Leanにない仮定や、形式化していない中間stepへの形式保証を足さない。

## 一つの見積で全工程を予約し、一度だけ精算する

生成時の前提整理・検索・分岐判定は共通費用として一度だけ見積もる。表の生成二経路には、その後に行う処理を示す。

| 操作と経路 | 上限見積に含む処理 | 成功精算に必要なもの |
|---|---|---|
| 通常の自然言語生成 | 生成・有限の修正・独立QA | 証明または反証の最終本文とQA承認、全モデルreceipt |
| 自動の正式候補経路 | 検証・意味レビュー・説明生成・有限の修正・独立QA | accepted証拠、元の命題との対応承認、説明QA、全モデル/資源receipt |
| Lean検証単体 | 固定profileの最大検証資源 | accepted証拠と資源receipt |
| Lean説明 | 必要な新規検証・説明・有限の修正・独立QA | accepted source、source結合済み説明QA、全モデル/資源receipt |

生成quoteは共通費用に二経路のうち大きい方の上限額を加える。選択後のfallbackは実行しない。内部の工程数・出力token・時間を有限にし、各呼出し前に同じoperationのpermitを検査する。operation途中で予約を増やさない。モデルと資源の実費を既存基準で合算し、最後に一度だけ丸める。

既存artifactから意図して新しい説明を生成する要求は、別operationで説明・QAだけを消費する。新規検証と説明を含むoperationが説明QAで失敗した場合は全体の顧客消費ゼロとし、検証を別請求しない。保存したaccepted証拠を再利用して後日説明を依頼できる。

会計状態は処理状態と分けて `reserved / billing_pending / finalized / released_zero` を返す。未知receiptや応答喪失時は実行を停止・照会・fencingし、期限後は消費ゼロで確定して遡及課金しない。失敗・不確実・確認要求も試行量と資源上限には数える。共通会計、OAuth、冪等性の実装境界は[全体設計](design.md)に従う。
