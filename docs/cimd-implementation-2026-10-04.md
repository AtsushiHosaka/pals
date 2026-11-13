# CIMD認証の実装と接続設定

2026-10-04。PALS開発者向けの実装記録と設定手順。CIMDに対応したOAuth認可サーバーの入口を実装した。同日、実Cognitoの専用client作成と起動時検査まで進めた。公開URLへの配備とホストからのログインは未完了である。現在の設定と検証範囲は[実接続の記録](cimd-connection-evidence-2026-10-04.md)に記載した。

## 既存のPALSアカウントで認可する

CIMDは、クライアントがHTTPSのURLで自身の登録情報を提示する方式である。PALSは許可した文書を取得し、文書のclient IDとcallbackを検査する。そのURLを、既存PALSのCognito poolに置く専用のpublic app clientへ対応付ける。新しいユーザーや残高は作らず、Cognitoが発行したトークンの`sub`を既存会計のownerとして使う。

PALSの同意画面からCognitoのログイン画面へ進み、認可コードとトークンはCognitoが発行する。PALSはS256 PKCE、正確なresource・scope・callback、ブラウザの同意を検査してから交換する。認可サーバーのdiscoveryに載るissuerはPALSの公開origin、JWTのissuerは既存Cognitoであり、設定を分けて照合する。

| 入口 | 実装 |
|---|---|
| `/.well-known/oauth-authorization-server` | CIMD対応、S256、public clientの`none`方式を広告 |
| `/oauth/mcp/authorize` | 許可したCIMD文書の取得、callback照合、期限付き同意画面 |
| `/oauth/mcp/consent` | Origin・ブラウザnonce検査、一度だけ承認または取消 |
| `/oauth/mcp/token` | native code交換、署名付きJWT検査、refreshの一度限りの更新 |
| `/oauth/mcp/revoke` | DBで失効させてからnative refresh tokenを失効 |
| `/mcp` | JWT検査に加えてCIMDのaccess bindingと既存接続grantを確認 |

ログインだけではツールの実行権限を与えない。PALSの`/tools`で接続のscopeと利用上限を設定する。接続解除はトークンfamilyも同じDB transactionで失効させるため、JWTの有効期限内でも利用できなくなる。再接続しても、解除前のトークンは復活しない。

CIMD文書の取得では、DNSで得た全アドレスの公開性を確認し、その数値IPへ接続する。TLSのホスト検証、redirect禁止、16 KiBの文書上限、通信時間と同時実行数の制限を設けた。DBにはrefresh/access tokenのSHA-256だけを保存し、同意、更新の競合、再送、失効、容量と期限を管理する。

## ClaudeとChatGPTのcallbackを個別に登録する

初期対応は次の二形式に限定した。動的なクライアント作成、CLIの可変ポートcallback、`private_key_jwt`は対象外である。

| ホスト | CIMD URL | callback URI |
|---|---|---|
| Claude | `https://claude.ai/oauth/mcp-oauth-client-metadata` | `https://claude.ai/api/mcp/auth_callback` |
| ChatGPT | `https://chatgpt.com/oauth/{callback_id}/client.json` | `https://chatgpt.com/connector/oauth/{callback_id}` |

ChatGPTの`callback_id`は接続設定に表示される実値を使う。安定URLの`https://chatgpt.com/oauth/client.json`は、認可応答の`iss`対応が必要なため受け付けない。現在の構成はCognitoからホストへ直接callbackするため、`authorization_response_iss_parameter_supported=false`を返す。[OpenAIの認証仕様](https://developers.openai.com/plugins/build/auth)と[Claudeの認証仕様](https://claude.com/docs/connectors/building/authentication)に合わせた制限である。

## 接続設定が未作成なら、公開originとCognitoを先に準備する

公開origin、既存Cognitoログインdomain、ChatGPT接続設定のcallbackを実環境で確認した。以下はTerraform構成向けの手順である。稼働先のMac miniではEC2・Aurora向けのTerraformを適用せず、既存poolへの追加専用clientとMac向け署名付き配備を使う。実接続の成功記録とは分ける。

1. PALSの認可サーバー用HTTPS originと、正確な`https://…/mcp`を決める。既存poolにログインdomainを構成し、各ホストの専用public app clientを作る。
2. `pals-infra/terraform/production/external_mcp.tf`の`external_mcp_clients`へ実callback、短いscope名、CIMD URLを渡す。`external_mcp_cimd_public_base_url`にPALSのoriginを渡す。既存Web用clientを流用しない。
3. managed login version 2なら、専用clientのbrandingも作成する。現在のAWS providerにはbranding作成resourceがないため、別のprovisionerが必要である。API起動時には実AWSのdomain・client・brandingを読み取り、確認できなければ起動を拒否する。
4. 開発用DBで既存foundationと外部ツールschemaを整備した後、`PALS_DATABASE_RELEASE_URL`を使って`python -m app.release.cimd_oauth_migration --apply`を実行する。通常起動ではDDLを実行しない。本番適用は署名付きrelease admissionの追加まで拒否する。
5. Terraformの`external_mcp_oauth_candidates`から設定を生成する。補助スクリプトの利用方法は次節を参照する。APIの公開経路へ認可サーバーの各endpointを通す。
6. Claude・ChatGPTの実接続でS256、code交換、aud/resource、scope、既存`sub`、refresh、接続解除を確認する。確認前に`PALS_EXTERNAL_HOST_COMPATIBILITY_VERIFIED`をtrueにしない。外部ツールの受付には既存の料金・Lean・releaseの条件も必要である。

認証だけは`PALS_CIMD_ENABLED=true`、外部ツールは無効のままで起動できる。この段階は認可endpointの確認用で、MCPツール実行やホストからの全工程接続の証拠にはならない。`docker-compose.cimd.yml`は既存APIへの任意overlayであり、workerや外部ツールの受付を有効にしない。実Cognitoの検査を通る設定が必要で、LocalStackによる検査代替は認めない。

| 環境変数 | 値 |
|---|---|
| `PALS_CIMD_ENABLED` | 既定false。認可サーバーの構成を有効にする |
| `PALS_CIMD_CONNECTION_VERIFICATION` | 既定false。trueでは接続確認専用に限定し、外部ツールの有効化と併用を拒否する |
| `PALS_CIMD_PUBLIC_BASE_URL` | path・末尾slashのない正確なHTTPS origin |
| `PALS_CIMD_COGNITO_LOGIN_BASE_URL` | 同じpoolの実Cognitoログインorigin |
| `PALS_CIMD_CLIENTS` | `cimd_url`、native `client_id`、`redirect_uris`、短い`scopes`のJSON配列 |
| `PALS_EXTERNAL_CLIENTS` | 各CIMD clientに`auth_method="cimd"`を指定する |
| `PALS_EXTERNAL_AUTHORIZATION_SERVER_URL` | `PALS_CIMD_PUBLIC_BASE_URL`と同じ値 |
| `PALS_EXTERNAL_RESOURCE_URL` | 正確なHTTPS `/mcp`。native JWTのaud・scope prefixに一致 |

CIMD clientを分類したまま認可サーバーを停止し、外部ツールだけを有効にする設定は拒否する。DBでの失効確認を回避できないようにするためである。

## Terraformの出力から設定を生成する

`prepare-cimd-config.py`は、専用clientとログインdomainを準備したTerraformの出力を検査する。callbackとCIMDの対応、scope、issuer・JWKSの一致を確認し、公開設定だけを出力する。

```sh
terraform -chdir=pals-infra/terraform/production output -json \
  | python3 pals-scripts/prepare-cimd-config.py - > /tmp/pals-cimd-config.sh
```

終了codeが0のときだけ、生成したファイルを確認してshellへ読み込む。既定の出力は`export`を使うshell形式で、Dockerのenv_file形式ではない。JSONが必要なら`--format json`を使う。入力が不足・未準備・機微設定扱いの場合は出力を拒否する。

スクリプトは`PALS_CIMD_ENABLED`、外部ツールの有効化、ホスト互換性、料金policyを設定しない。Terraformの準備完了フラグも、実接続の確認やAPI起動時のAWS検査の代わりにはならない。

## ローカル検証と未検証の範囲を分ける

| 検証 | 結果と境界 |
|---|---|
| API単体の回帰 | 全体実行で1,909件通過、任意の実HTTPS検証2件は通常実行でskip |
| CIMD文書取得 | 単体98件。別途、実TLSでClaude・ChatGPT文書の取得2件通過 |
| 認証契約 | 95件通過。実RSA署名、callback・scope、CSRF、Cookie、受信上限と10秒timeout |
| 追加の認可service検証 | 25件通過。承認・bindingの順序、更新失敗、取消とcleanupを確認。native交換とDBは隔離しており実接続の証拠には使わない |
| 実PostgreSQL | CIMD repository 10件、認可router 5件、既存MCP・共有会計13件通過。production拒否と列権限のdriftは変更後に再検証 |
| Terraform | mock provider 20件、fmt・validate通過。AWS applyは未実行 |
| 設定補助 | 28件通過。実APIの設定modelとの整合性、未準備・重複・callback差替えの拒否を確認 |
| 静的検査 | 新規認証コードのRuff・mypy通過 |

実DB・署名・文書取得の検証は、Cognitoへのcode/token交換やホストの接続完了を代替しない。実Cognitoと公開URLの設定、production release admission、Claude・ChatGPTの全工程確認が残っている。

APIの検証はPython 3.12の既存`.venv`、DB試験は既存PostgreSQL 16を使った。主な実行入口は次のとおりで、全て終了code 0である。DB試験用の接続文字列は記録しない。

```sh
# pals-api/ から実行。通常の回帰では任意のlive HTTPS試験のみskipする。
.venv/bin/pytest tests/unit -q
.venv/bin/pytest tests/unit/test_cimd_oauth_service.py -q
.venv/bin/pytest tests/integration/test_cimd_oauth_repository.py -q
.venv/bin/pytest tests/integration/test_cimd_oauth_routes.py \
  tests/integration/test_external_tools_adapters.py \
  tests/integration/test_external_tools_accounting.py -q
# root から実行
pals-api/.venv/bin/python -m pytest pals-scripts/tests/test_prepare_cimd_config.py -q
```

DB試験は試験自身が作る一時databaseを削除し、既存containerを再利用した。Compose overlayは`docker compose ... config --no-interpolate --quiet`で構造を検査し、stackは起動していない。独立レビューで検出したURLの正規形、Cookie重複、応答上限、CIMD分類を外した失効確認の回避を修正した。今回の判断はWORKING認証設計に対するローカル実装であり、仕様の承認や本番公開の完了を示さない。

実装は`pals-api/app/application/services/cimd_oauth.py`、HTTP入口は`pals-api/app/api/routes/cimd_oauth.py`、永続化は`pals-api/app/infrastructure/repositories/cimd_oauth.py`にある。設計の根拠は[認証仕様](../specs/external-lean-integration/authentication.md)、[MCP認可仕様](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)、[AWSのtoken endpoint](https://docs.aws.amazon.com/cognito/latest/developerguide/token-endpoint.html)を参照する。設定時の不明点はこの開発チャットで確認する。
