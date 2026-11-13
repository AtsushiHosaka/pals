# 外部数学ツールの実装と公開条件

2026-10-04。PALS開発者向けの実装記録。三操作のAPI、MCP、ワーカー、共通会計、Web画面を追加した。本番公開とClaude・ChatGPTからの実接続は未完了である。

| 入口 | 実装した動作 |
|---|---|
| Web `/tools` | 証明生成、Lean検証、Lean説明。見積り確認、履歴、証拠、クライアントの権限・上限・解除 |
| REST `/v1/external-tools` | account、environments、connections、quotes、operations、artifacts |
| MCP `/mcp` | 三実行ツールと五補助ツール。JSONの応答を使うStreamable HTTP、OAuthの保護リソース情報、ツール別の入出力schema |
| 内部ワーカー | claim、モデルpermit/receipt、API経由の検証、終端結果の保存。既存SQSへoperation IDだけを配送 |
| private verifier | 既存reconcilerとmTLSを再利用。ソース・要求・環境を照合し、型・公理・CPU時間を記録。永続execution IDで再実行を防止 |

証明生成では、既存の厳密なDraft参照と正式Recipeを選択できた場合に、自動でLean検証へ進む。選択できない場合は自然言語回答と独立QAを実行する。形式経路を選択した後の失敗は終端とし、修復や自然言語成功への切替を行わない。入力に検証モードの選択欄は追加していない。

初期の検証対象は名前付きの`theorem`・`lemma`である。匿名の`example`、任意プロジェクトのビルド、未許可import、メタプログラム等は対象外とする。匿名Recipeを選択した場合も成功へ読み替えず、未対応の診断を返す。完全な宣言型と`expected_type`の一致、自然言語との対応レビュー、表示本文のQAを別項目で扱う。

Lean説明は、新規コードを検証してから生成するか、所有するaccepted artifactの証拠を再利用する。再利用時は同じ環境・ソース・型・公理方針を照合し、再compileしない。説明に対して独立QAを実行する。

会計には既存の`token_operations`とowner lockを使う。別の残高やStripe契約は作らない。一つのquoteで全工程の上限を予約し、成功条件と全receiptが揃った時に一度だけ実績を精算する。失敗、確認要求、不確実な結果は顧客消費ゼロになる。未知receiptは期限後にゼロで確定し、後から課金しない。失敗も試行制限には数える。

| 検証 | 結果と範囲 |
|---|---|
| API単体テスト | 既存の全単体テストが通過。MCPの新規９テストで実RS256、aud/client/scope、改ざん、入力制限、公開証拠の変換を確認 |
| 実PostgreSQL・REST・MCP | 新旧会計を合わせて28テストが通過。並列再送、共有予約、解除、owner分離、失敗ゼロ、受付停止後の回収、既存会計を確認 |
| 実Lean・mTLS | 実コンパイラによる受理、引数付き命題の完全な型、要求型の不一致、catalog helper、同じexecutionのPOST/GET・永続照会を確認 |
| ワーカー・verifier回帰 | 対象284テスト成功、任意の実Lean試験１件は通常実行でskip。別途、実Lean・mTLSの２試験が成功。モデル呼出しとQAの会計、artifact再利用、応答解析を確認。実providerへの全工程通信の証拠には使わない |
| Web | 既存101ファイル・1142テスト、新規の最終16テスト、型検査・対象ESLintが通過。状態取得の有限な再試行と同じoperationの復旧を確認 |
| Terraform | fmt・validateとmock providerの５テストが通過。既存poolを使う専用OAuthクライアントを追加。AWS applyは未実行 |

ホストからのOAuth接続、実providerによる生成・独立QAを含む全工程、認証済みブラウザ操作、本番配備の証拠は、上のローカル検証では代用できない。接続互換性は[OpenAIの認証仕様](https://developers.openai.com/plugins/build/auth)、[MCP認可仕様](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)、[AWS Cognitoの認可エンドポイント](https://docs.aws.amazon.com/cognito/latest/developerguide/authorization-endpoint.html)、[Claudeの認証仕様](https://claude.com/docs/connectors/building/authentication)に従って実ホストで確認する。

設定はAPIの`ExternalToolsSettings`、料金・制限は`ExternalToolPolicy`に集約した。既定では無効で、資源単価に既定値を置いていない。

| 設定 | 用途 |
|---|---|
| `PALS_EXTERNAL_ENABLED` | API・reconcilerの構成を有効にする。既定false |
| `PALS_EXTERNAL_HOST_COMPATIBILITY_VERIFIED` | 実OAuthの確認後に設定する。既定false。API構成は未確認のまま起動できない |
| `PALS_EXTERNAL_RESOURCE_URL` | 正確なHTTPS `/mcp`。JWTのaudとカスタムscopeのprefixに一致させる |
| `PALS_EXTERNAL_AUTHORIZATION_SERVER_URL` | 実discoveryのissuer。仮のdiscovery情報を作らない |
| `PALS_EXTERNAL_CLIENTS` | 登録済みclientのJSON配列。`client_id`、`name`、短いscope名、任意の`accepting`を持つ |
| `PALS_EXTERNAL_POLICY` | 承認済みの資源価格、三操作のcap、試行数、同時実行、receipt期限等のJSON。試験料金を本番料金に流用しない |
| `PALS_EXTERNAL_ACCEPTING` | 新規受付の全体停止。falseでも既存処理の回収とWeb読取りを維持する |
| `PALS_EXTERNAL_ACTIONS` | 三操作それぞれの新規受付フラグ。全三キーを指定する |
| `PALS_EXTERNAL_ALLOWED_ORIGINS` | 許可するOriginのJSON配列 |
| `PALS_VERIFIER_TOOLCHAIN_SHA256` | 既存のadmitted verifier binding。policyの環境hashと照合する |
| `PALS_EXTERNAL_TOOLS_ENABLED` | worker・verifierの外部operation対応を有効にする |
| `PALS_EXTERNAL_EXECUTION_DIRECTORY` | verifier専用の永続ディレクトリ。UID所有・書込み権限・symlinkを検査し、request tmpfsを拒否する |

policyの環境IDは`pals-lean-v1`、ソース上限は65,536 bytes、実行時間は300,000 ms、直接提出のimportは`Mathlib`と`Lean`に固定した。Lean版は既存Recipe環境と一致させる。CPU permitは複数子プロセスを含む上限700,000 ms以上、メモリの保守的上限は4,096 MiB × 310,000 ms以上を要求する。現行inspectorはメモリ積分を計測しないため、メモリ単価が非ゼロなら受付しない。メモリを料金対象から外すCPU単価の方針にも、別途承認が必要である。

APIはWeb用トークンをMCPで再利用しない。署名、issuer、aud、client、scopeを検査し、DBの有効な接続grantも確認する。OAuthログインだけでは実行権限を与えない。利用者はPALSの`/tools`からgrantを作成し、上限と権限を指定する。接続を解除すると未失効トークンでの新規実行・結果取得も拒否する。

既存Cognitoを維持するCIMD認可基盤を追加した。authorize/token、文書取得・検査、ブラウザ同意、refresh・即時失効を実装した。設定手順と検証範囲は[CIMD実装記録](cimd-implementation-2026-10-04.md)を参照する。AWS・ホストの実接続と本番release admissionは未完了である。

workerには既存のPFI provenanceと正式Recipe selectorが必要である。外部経路のembeddingは計測対応したOpenAI構成に限定する。候補の並べ替えも、実際に送るRFC 8785のバイト列を変えずにpermitとreceiptで計測する。通常経路の設定を変更して外部ツールを有効にする処理は行わない。

ローカルmigrationの入口は`python -m app.release.external_tools_migration --apply`である。`PALS_DATABASE_RELEASE_URL`と既存foundationを使う。通常起動ではDDLを実行しない。本番の署名済み会計manifestは追加schemaを承認していないため、本番適用を明示的に拒否する。新manifestとrelease admissionの検証が必要である。

`docker-compose.external-tools.yml`は既存e2e構成への任意overlayである。使用時にはUID 65532・mode 0700の永続ホストディレクトリを事前に用意し、`PALS_EXTERNAL_EXECUTION_HOST_DIR`へ指定する。ディレクトリが永続媒体に置かれていることは配備側で確認する。既存三ファイルの後にoverlayを追加し、試験設定で`docker compose config --quiet`が通過した。スタックの起動は行っていない。

公開前には資源方針と保持期間を確定し、両ホストでS256、resource/aud、callback、scope、refresh、既存subの維持を確認する。続いて本番migrationの承認と、実provider・QA・verifierを通した三操作の限定試験を行う。これらの条件が揃うまで、既定の無効設定を維持する。
