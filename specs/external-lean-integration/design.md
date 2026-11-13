# 三つのMCPツールを同じ認証・証拠・残高につなぐ設計案

既存のPALSプランと残高をWeb・Claude・ChatGPTで共有し、命題の証明生成、提出Leanの検証、Lean証明の説明をPALS内で処理する。

2026-10-04。認証・検証・会計の共通構成を決めるための設計案。[要件](requirements.md)のEXT-001〜016を対象とする。残高共有の方針D1はユーザー確認済み。生成時の自動切替D4もユーザー確認済み。会計・正しさ・実接続を確認した処理だけ有効にする。

## 三つの操作を共通サービスで受け付ける

```mermaid
flowchart LR
  C[Claude plugin] --> M[共通 MCP gateway]
  G[ChatGPT plugin] --> M
  O[他AIエージェントの直接登録] --> M
  M --> A[認証と接続権限]
  A --> S[PALS operation 受付]
  W[PALS Web] --> S
  S --> Q[利用枠と outbox]
  Q --> R[API reconciler]
  Q --> P[生成・説明 worker と独立 QA]
  P --> R
  P --> D
  R --> V[内部 Lean verifier]
  V --> R
  R --> D[所有者付き結果と証拠]
  D --> M
  D --> W
```

外部ホストは命題またはLeanコードを渡し、PALSは操作ごとのworker・verifierを使う。生成は検索結果と正式候補の厳密な対応に応じて自動分岐する。検証単体はモデルを呼ばず、生成・説明はPALSのモデル実usageと独立QAを記録する。MCPは業務サービスのadapterとして `pals-api` に置き、内部verifierのポートやworkerの更新APIを公開しない。gatewayから業務層には検証済みprincipalを渡し、外部Bearer tokenを別のaudienceのサービスへ転送しない。

`pals-agent` は既存のcompilerと証拠を作る機能を提供する。新たなクライアントごとにverifier・DB・生成workerを複製しない。

ChatGPT・Claudeの主な導入方法はpluginの追加とPALSアカウント連携である。pluginにスキルとサービス接続をまとめ、共通MCPは内部のツール通信に使う。他AI向けの直接登録は互換経路として維持する。形式、登録、公開の条件は[plugin配布設計](plugins.md)に従う。

## 既存コードの境界と、追加が必要な契約を確認する

| 現行の境界 | 確認した位置 | 新設計への影響 |
|---|---|---|
| Cognito owner | `pals-api/app/core/auth.py:67` | `sub` がアカウント識別子。現行のWeb用JWT検証器は単一clientを検査し `aud` 検査を無効化しているため、MCP専用の厳格な認証が必要 |
| 正式な証明の受付 | `pals-api/app/api/routes/proof_jobs.py:193` | ownerの `chat_id` とidempotency headerが必要。外部コードの検証だけを行う経路ではない |
| 候補の正式な検証 | `pals-api/app/application/services/candidate_verification.py:50` | reconcilerの証拠が正しさの根拠。compile成功後に `semantic_review` がある |
| 自然言語生成 | `pals-api/app/api/routes/proof_requests.py:93`、`pals-agent/pals_agent/proof_reuse.py:345` | 生成と独立QAを再利用できる。現行はLeanを実行しない。反証も回答になり得るため結論種別を追加 |
| 自動候補選択 | `pals-agent/pals_agent/recipe_attempt.py:32` | 正規化OpenMathの厳密一致、Draft revision/digest、一意の正式Recipeを確認する。検索スコアを使った一致保証へ変えない |
| Lean説明 | `pals-agent/pals_agent/explanations.py:432`、`pals-api/app/infrastructure/repositories/explanation_retry.py:97` | verified sourceと独立QAの契約を再利用する。外部verification artifactとのadapterと説明全工程のtoken会計が必要 |
| 通常回答の契約 | `pals-api/app/domain/models/proof_request_contract.py:1` | `llm_assessed` をLean検証結果に転用しない |
| USD会計 | `pals-api/app/infrastructure/repositories/token_accounting.py:111` | quote/hold/permit/receiptは通常回答に結合。検証専用の処理と単位は追加設計が必要 |
| 正式な証明の会計制限 | `pals-api/app/infrastructure/repositories/billing_products.py:32` | USD tokenプランを旧回数制として扱う操作は拒否する。adapterで回避しない |
| 内部compiler | `pals-agent/pals_agent/lean_verifier/http_server.py:139` | mTLSの内部経路を維持 |
| 入力の禁止構文 | `pals-agent/pals_agent/lean.py:85` | `sorry`、任意公理、危険な構文等の拒否を維持。外部入力にも適用 |

位置は2026-10-04の作業ツリーを読んだ結果であり、実稼働の保証ではない。既存の変更には手を加えていない。

## Cognitoの同じ利用者に、クライアント別の権限を付ける

既存Cognito poolを認証元に保ち、CIMD対応の認可経路を用意する。ホスト別の登録済みOAuth clientは初期試験用とする。Cognitoの認可ファサードと既存OAuth brokerを比較し、基盤の適合を確認してから採用する。CIMD、issuer、callback、refreshと接続grantの境界は[認証設計](authentication.md)に従う。[Cognitoの認証経路](https://docs.aws.amazon.com/cognito/latest/developerguide/authorization-endpoint.html)、[resource binding](https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools-define-resource-servers.html)。

MCPのprotected-resource metadataは正式なMCP URIと認可サーバーを示す。OAuth clientの登録方式、PKCE S256、許可callback、必要scopeは両ホストで検証する。実際に対応していないCIMD/DCRはmetadataに載せない。ChatGPTのcallbackは接続設定に表示されたURIを登録し、固定値を推測しない。[MCP認可仕様](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)、[OpenAIの認証要件](https://developers.openai.com/plugins/build/auth)。

MCP専用認証では署名、issuer、期限、`token_use=access`、許可 `client_id`、MCP URIに一致する `aud`、scopeを検査する。Web用tokenを受け入れるために検査を緩めない。実Cognito discoveryにホストが要求するmetadataがない場合は停止し、Cognitoを上流OIDCにする既存のOAuth基盤を比較する。自作のOAuthサーバーで不足を補わない。

各接続はPALS Webで権限を認めてから利用する。CognitoのログインだけではPALSの処理や消費への同意を確定しない。利用者は接続先、コードが外部ホストとPALS間で渡ること、三操作の利用上限を確認する。Web上の登録済みclient選択と、実際に検証したtokenのclientを一致させる。

内部の `connection_grant` はowner、OAuth client、scope、利用ポリシー、接続ごとの上限、有効/解除状態、revisionを保持する。同じowner・clientについて初期は一つの権限を使う。ツール入力にはowner、契約、client、許可額を指定する権限を与えない。クライアント名は表示用、課金上の主体は常に検証したCognito `sub` とする。

scopeは読取りのaccount.read、environment.read、operation.read、artifact.readと、実行のgeneration.write、verification.write、explanation.writeに分ける。すべてに `<MCP resource>/` を付ける。generation/explanationのgrantは、そのoperation内で必要な検証工程も許可する。独立した検証要求にはverification.writeを必要とする。外部要求と新規受付の直前で有効grantを確認する。受付済み内部処理には、保存済みadmission/grant revisionとworker権限を用いる。解除は以後の新規受付・結果取得を止め、受付済み処理は元の上限内で終了させる。PALS Webの読取りと契約は維持する。

## 三つの実行ツールと五つの補助ツールを公開する

中心となる `pals_generate_proof`、`pals_verify_lean`、`pals_explain_lean` は、別の閉じたschemaを持つ。残高、環境、見積、状態、成果物の取得を補助ツールへ分ける。入力・結果・自動切替の詳細は[ツール契約](tools.md)に集約する。

quoteはモデルもcompilerも呼ばず、短命の保存だけを行う。実行は必須keyで冪等性を持ち、保存したoperation IDとpoll間隔を返す。読取りは新規処理を起動しない。ツールにowner、料金、任意のパス、S3 URI、コマンド、package URLを指定させない。OAuth metadataとMCP annotationsはUIの手掛かりであり、サーバー認可の代用にしない。[ツールの定義](https://developers.openai.com/plugins/build/mcp-server)。

切断は取り消しにしない。初期ツールには取消しを含めないため、接続管理画面とtool descriptionでこの扱いを示す。新たな説明要求や、ホストがコードを修正して検証する要求は新しいquote/keyを使い、共通の利用制限を受ける。

## 生成の自動切替は既存の厳密なRecipe選択へ接続する

候補の探索と正式候補の選択を分ける。自然言語の元の命題・仮定を保存し、正規化OpenMathとの対応レビューを記録する。既存PFIの `exact_equivalence`、五項目のDraft v4 digest、一意なproof method、承認済み `exact_target` alignment、環境互換性、lifecycleを確認してから正式なLeanコードと証明方法を管理するRecipeを選ぶ。typed profile等の未対応形式はPFIへ読み替えない。[Recipe要件](../lean-recipe-catalog/requirements.md)に従う。

有効な対応候補がなければ通常の生成と独立QAへ進む。catalog障害、hash不正、認証失敗は「候補なし」へ読み替えない。正式Recipeの選択後はコードを変更せず、検証・意味レビュー・説明QAを行う。検証失敗はそのoperationの終端とし、自然言語生成へのfallbackやLLM修復を初期契約に追加しない。初期APIに検証モードの選択欄を置かず、結果へ実際の分岐と理由を返す。

これは新設の外部生成operationの契約である。既存Webの通常Sendの[Leanを実行条件にしない契約](../proof-request-reuse/requirements.md)は変更しない。Webには同じ新operationを使う専用の入口を設ける。

## 検証専用jobは、通常回答や生成jobと区別する

新設 `verification_job` はownerとconnectionに属し、対象宣言とexpected typeを保持する。source/environmentのdigestで検証対象を固定し、policy、quote、operation、状態も同じjobに結び付ける。sourceは既存の所有者付き保存基盤へ保存し、機密内容を課金台帳やログに複製しない。共通operationが内部jobと所有者付きsourceを参照する。Webはチャットの自動作成をせず、三操作の履歴として表示する。

状態は `queued → checking → accepted / rejected / timed_out / failed` とする。`accepted` は正式な型と証拠への結合まで成立した場合だけ使用する。単なるcompiler成功は中間証拠として保持し、照合ができなければ成功へ進めない。保存済みの終端状態は、重複通知で変更しない。

reconcilerは永続化した外部sourceを取得し、既存の隔離verifierを呼ぶ。候補のprovenanceに外部提出を表す閉じた型を加え、workerが `model` や `recipe` と偽って提出する経路を作らない。内側の検証claimとleaseは外部OAuthの接続権限と分ける。

### 型・公理を照合し、証拠へ結び付ける

自然言語の依頼全文を初期の検証入力に要求しない。指定された `expected_type` は呼出し元が渡した形式命題として扱い、検証結果から自然言語の意味が正しいとは言わない。`expected_type` 省略時は抽出した完全な型を返し、形式命題の一致は `not_requested` とする。生成operationでは、自然言語との意味比較を独立したモデル工程・QA・会計として追加する。

入力は許可された固定importsと単一の対象theorem/lemmaに限定する。信頼するinspectorが、完全修飾したkernel宣言の型を引数・暗黙引数を含めて抽出する。`expected_type` が指定された場合は、独立したbaseline環境で閉じた形式命題をelaborationし、完全な型のdefinitional equalityを検査する。universeの対応とbinder名の正規化を固定し、未対応のuniverse・自由変数・穴・未解決metavariableは拒否する。名前の隠蔽や追加定義がexpected typeの意味を変えない環境で比較する。

たとえば `theorem t (h : False) : False := h` の型は `False → False` であり、expected typeが `False` なら拒否する。既存の `:` 以降を抽出する字句処理だけでは、この検査を完了できない。対象proofの依存公理もinspectorが抽出し、環境の許可リストと照合する。利用者に `#print` 等を実行させる代わりに、固定したtrusted inspection harnessを使う。未対応構文や証拠の欠落があるときはacceptedにしない。

```json
{
  "verification_job_id": "server-issued-id",
  "status": "accepted",
  "evidence": {
    "kind": "lean_kernel_accepted",
    "source_sha256": "64-hex-digest",
    "environment_id": "server-published-profile",
    "target_declaration": "submitted_target",
    "formal_goal_match": "matched",
    "natural_language_alignment": "not_checked",
    "axiom_policy": "matched"
  },
  "usage": {"policy_id": "approved-policy-id", "state": "finalized"}
}
```

上記は出力項目の例であり、成功例や署名済み証明ではない。実際のdigestは検証したバイト列に結び付く。rejectedは構文・proof・policyの診断、timed_outは時間制限、failedは基盤エラーとして返す。いずれも数学的な反証を意味しない。

検証専用の内部request/result schemaを追加する。既存のmTLS attestationは新たな型・公理・資源証拠をすべて結合する契約ではないため、そのまま流用しない。

一つの認証された結果に結び付ける項目を次に示す。

| 証拠の関係 | 必須項目 |
|---|---|
| 提出内容と実行内容 | 元sourceとmaterialized harnessの各digest、expected typeの指定有無と値、対象宣言の完全な型、公理 |
| 検証環境と方針 | toolchain/mathlib/deployment、inspector version、policy、制限 |
| 実行と使用量 | 実行ID、終了結果、資源receipt |

MCPには内容を絞った結果とownerに属するURLを返す。失敗時も提出コードをownerが取得できるが、検証済みと表示しない。既存proof jobの「verifiedのときだけsourceを返す」契約は変更しない。

## 三操作の全工程を同じ残高で予約・精算する

既存USD商品はsandbox案のPlus USD10、Pro USD20、Research USD100。legacy/complimentary/Freeと別の会計である。これを本番価格として広告せず、現在の実アカウントが持つ契約とsourceを既存resolverから取得する。Stripeのcustomerと契約は既存のまま一つとする。課金仕様の根拠は[個人課金要件](../individual-billing/requirements.md)。

`generate_proof`、`verify_lean`、`explain_lean` operationと、モデル/資源receiptを共通token会計へ接続する。既存の会計対象は `request_id` に固定されている。これを三操作の内部jobにも対応させ、対象の処理種別を検査する。owner、quote、permit、終端条件を維持する。Web・Claude・ChatGPTで同じ残高とper-request上限を検査する。Freeや無償ProにUSDプランの残高を作ったことにせず、会計未対応の場合は受付前に拒否する。

### 計算資源を利用トークンへ換算する

換算はoperationに固定した有理数の資源価格から行う。`processing_value = CPU_ms × rate_CPU + memory_MiB_ms × rate_memory` を基本候補とし、同じ費用を二つの係数に含めない。使用量は信頼するexecutorが取得し、利用者の自己申告は使わない。メモリは単なるpeak値を時間量に読み替えず、計測方法をポリシーに固定する。費用が重なる場合や量を計測できない場合は、そのprofileを有効にしない。

モデル実usageは既存の価格snapshotで費用へ換算し、資源費用と合算する。`actual_utilization_tokens = ceil((model_value + processing_value) / utilization_token_value)` とし、全工程を合算した最後に一度だけ切り上げる。分母は既存ポリシーの基準値を参照し、資源価格の数値は実測後に承認する。モデル用token usageを捏造して換算しない。価格snapshotと資源計測方式はoperationの途中で変更しない。実績が小さい場合は1 token未満の費用も最後の丸めに含む。

### 共通残高を予約し、receiptで精算する

受付前に全工程の最大費用をquoteへ結び付ける。自動生成は共通の検索・判定費用に、通常生成+QAと正式検証+意味レビュー+説明生成+独立QAの大きい方を加える。選択後のfallbackを行わないため、二経路を連続する予算は含めない。有限の内部修正や再レビューは各経路の上限へ含める。対象artifactの検証証拠を再利用する説明では、新規compile費用を予約・精算しない。ownerの共通lockを取得し、契約期間、共通残量、request cap、接続のused+reserved、quoteと入力を再検査する。token hold・接続上限の予約・job・idempotency receipt・outboxは同じDB transactionで作成する。解約や期間更新があっても、精算は受付時の期間へ記録し、旧期間の解放を新期間の付与にしない。接続の解除も同じowner lockを使い、受付との競合を直列化する。

モデルの検索・判定・生成・修正・意味レビュー・説明・QAは、それぞれ呼出し前のpermitと実usage receiptを必要とする。各compileもclaimに結び付く資源permitを必要とし、終了時のreceiptは成功・失敗とも残す。成功精算は操作別に判定する。検証単体は保存済みaccepted証拠、通常生成は最終回答の独立QA、正式生成・説明はaccepted sourceと意味/説明QAを必要とする。全工程のpermitとモデル/資源receiptも確定させる。既存の通常回答向け独立QAを空の成功として代用せず、検証専用の成功条件を別に実装する。actualがcapを超えそうな実行は開始せず、残り時間・資源を拘束する。

完全な証拠とreceiptが同時に揃う場合は、操作別の成功結果の保存と一度だけの精算を同じtransactionで行い、余ったholdを解放する。receiptが未確定の場合は、証拠の保存と耐久性のあるfinalization通知を同じtransactionに入れ、処理の成功と `billing_pending` を分けて表示する。会計状態の確定はoperation lockのもとで一度だけ行い、receipt到着と回復期限の競合も直列化する。

rejected/timed_out/failedや解決できないusageは顧客消費ゼロとし、holdを元の期間へ戻す。回復期限後は消費ゼロで会計を確定し、後着receiptで遡及課金しない。期限はpolicyの必須値とする。会計の失敗で受理済みの形式証拠を「命題が偽」に変更しない。複合operationの途中で検証だけを別精算しない。説明失敗時も受理済み形式証拠は保持し、次の明示的な説明要求で再利用できる。通常回答の独立QAと精算条件は変更しない。

### 失敗時も計算資源を制限する

失敗した処理の顧客消費をゼロにする方針に加え、開始回数、計算量、同時実行、待ち行列のhard limitを設ける。失敗も資源側の制限には数える。資源量が不明なら確認できる上限を使用済みとして拘束し、無料の再試行を無制限に許可しない。全入口で共有する負荷の制限として管理する。接続の再登録や解除でアカウントの試行量をリセットしない。

MCPの状態取得、ソース取得、同じ受付の再送は新規消費を発生させない。購入・解約や予算引上げはPALS Webの利用者操作で行い、モデルが勝手に切り替えるツールを作らない。

## 再送しても同じ一件を処理する

idempotency keyは既存形式に合わせた32〜128文字のURL-safe値を必要とする。DBの一意境界はownerとkeyとする。action、命題と仮定、source/artifact digest、target、expected type、言語、environment、自動分岐方針、資源policyのcanonical digestを比較する。quoteの更新やchannel名だけで別依頼へ変えない。

元のidempotency receiptがある場合は、現在の本人確認と接続権限を確認してから、quoteの期限や残量より先にその受付を返す。同じkeyの内容変更はconflict、他ownerの結果はnot foundとする。quoteの再使用は拒否し、古い受付情報を削除する場合もkey再使用を拒否するtombstoneを保持する。保持期間は新機能のポリシーとして実装前に固定する。

workerの配送重複はleaseと候補IDで抑制する。内部verifierに永続したexecution ID・状態・結果の照会とfencingを追加する。現行の同期HTTPと一compile slotだけでは応答喪失後の重複開始を防げない。保存応答が不明なら同じexecution IDを照会し、未確認のまま再compileしない。

外部jobでのcompiler timeoutは終端timed_outとし、自動のcompiler再試行へ進めない。transport障害の回復には有限の期限・回数を設定する。計算処理のexactly-onceは仮定せず、孤立した実行の終了確認または実効的なfencingを行ってから、新しい実行を開始する。再処理時も同じ予約内で資源permitを確認し、顧客へ二重精算しない。モデル呼出しも応答不明のまま自動で再送せず、同じcallのreceiptを回収する。

## 公開範囲を狭く保ち、検証器の制限を強める

現行verifierは固定toolchain、socket制限、読み取り専用workspace、非root、秘密情報を引き継がない子プロセス等を使う。現在のLeanは `v4.32.0-rc1`、mathlibは `8b62164d808cd0f23b7d8cc28190a6c1a1bb483a`。外部仕様では、取得APIを通じて環境版を示し、将来の既定値をこの値に固定しない。

現行の本番用runtime設定にある最大実行時間300秒や一compile slotは既存境界であり、外部公開用の適正値として承認されたものではない。実測した軽量profileを追加し、ソース、出力、時間、メモリ、プロセス数、待ち行列、アカウントの試行量をすべて有限にする。必要な上限が未設定なら当該操作を拒否する。`natural-only` のruntimeでは形式工程を起動しない。通常生成は、その経路のadmissionと会計が利用可能な場合に限って受け付ける。

Web・APIの公開ルートに `/mcp` と必要なOAuth metadataを追加するが、verifier、DB、管理・release経路は公開しない。Cloudflare等の入口がホストからの認証要求やHTTP transportを通せることを確認する。公開URLやapp listingの審査完了はこの設計では保証しない。

診断はサイズを限定してデータとして返す。ソースのコメント・compilerの文字列をtool instructionに混ぜない。利用者のコード、外部会話、token、内部ログをアクセスログや会計台帳へ残さない。成果物の保持・削除はWebと共通の所有者ポリシーに接続し、新しい無期限保存を暗黙に追加しない。

## 実装は追加方式で進める

| 担当repository | 変更する境界 |
|---|---|
| pals-api | MCP adapter、専用OAuth verifier、接続grant、三操作の受付・自動分岐・artifact adapter、所有者付き結果、全工程会計、DB migrationとreadiness |
| pals-agent | 既存生成・説明・独立QAとの接続、外部候補のprovenance、固定profile、対象型・公理の証拠、資源receipt、既存隔離境界の再確認 |
| pals-webfront | 接続管理、上限確認、三操作の履歴、分岐と証拠の範囲、エラー表示 |
| pals-infra | 公開ルート、ホスト別Cognito client、scope、secret-safe設定、内部経路の保護 |
| pals-observability | 内容を含めない接続失敗・待機時間・資源量・精算状態の集計 |

初期状態は受付を無効にする。既存job・会計・sourceのcontractを保ち、追加migrationはdisposable DBで検証する。チャネル停止は新規受付のみを止め、保存済み処理の回収とWebの読取りを継続する。公開の判定には[タスク表](tasks.md)の実接続と負例の証拠を必要とする。
