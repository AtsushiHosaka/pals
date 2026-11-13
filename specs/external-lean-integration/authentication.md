# CIMD対応の認可経路を既存Cognitoアカウントへつなぐ

2026-10-04。ユーザーのCIMDに関する指摘を反映した認証設計。OAuthの実接続は未完了であり、この文書は認証機能の完成を示さない。既存PALSのCognito pool、アカウント、プラン、残高を維持する。

## ユーザーの本人確認とクライアントの識別を分ける

MCPのHTTP認可にはOAuth 2.1を使う。PALSへのログインで利用者を確認し、scopeと接続grantでツールの利用を許可する。クライアントが自身のHTTPSメタデータ文書のURLを`client_id`として提示する仕組みがCIMDである。CIMDだけで利用者の本人確認やPALS残高の利用許可は成立しない。[MCP認可仕様](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)。

ChatGPT・ClaudeにはCIMDを優先する認可経路を用意する。CIMDは2025-11-25版でSHOULDとされ、登録済みクライアントも認められている。DCRは必要なホストが確認できた場合の互換経路とし、初期公開の必須条件にはしない。公開クライアントの認証方式`none`は、token endpointでclient secretを要求しない意味である。利用者のログイン、PKCE、同意、Bearer検証は必要になる。[2025-11-25版](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)。

OpenAIの現行認証ガイドは2026-07-28版も参照する。PALSのMCP transportが受け付ける版と、ホストが認可サーバーへ要求する条件は分けて確認する。この文書の追加だけでtransportの対応版は変わらない。

| ホスト | 公式仕様で確認した条件 |
|---|---|
| ChatGPT | CIMDを推奨。`none`と`private_key_jwt`に対応。S256のdiscoveryが必須。実際のクライアント認証方式はASとCIMD文書の対応方式から選ぶ。[OpenAI Docs](https://developers.openai.com/plugins/build/auth) |
| Claudeのホスト型アプリ | ASが`client_id_metadata_document_supported: true`と`token_endpoint_auth_methods_supported`の`none`を広告した場合にCIMDを選ぶ。S256も必要。[Claude認証仕様](https://claude.com/docs/connectors/building/authentication) |

初期対象はChatGPTとClaudeのホスト型アプリである。Claude CodeやCodexのローカルcallbackは別に互換性を確認し、ホスト型アプリの試験だけで対応済みと表示しない。

## 今の実装は登録済みCognitoクライアントに限定される

APIにはprotected-resource metadata、Bearer検証、scope検査、DBの接続grantがある。一方、認可サーバーのauthorize/token endpoint、CIMD取得・検査、OAuth同意のブラウザフローは実装していない。`/tools`のgrant作成はOAuthフローの代わりにはならない。

`ExternalClientSettings`は128文字以内の短い登録済みIDを要求し、JWTの`client_id`を固定allowlistと照合する。DBのgrantは256文字以内、解除APIはclient IDを単一path segmentとして扱う。URLを許容するだけではCIMD対応にならず、JWTのissuer検査を緩めても解決しない。Terraformのホスト別app clientは、登録済みクライアントを使う試験用の構成である。

AWSのサンプルは、CognitoのURL client ID・CIMD・DCRの不足を認可ファサードとshadow app clientの対応表で補っている。Cognito自身がCIMDを処理する構成ではない。[AWSサンプル](https://github.com/aws-samples/sample-serverless-architecture-cimd-with-cognito)。

## Cognitoを維持する認証ゲートウェイを比較する

PALSの認可経路にCIMD対応のゲートウェイを置く方針を推奨する。暗号処理、認可コード、refresh tokenを独自に一式実装する前に、既存基盤の適合を確認する。

| 候補 | アカウントとトークンの境界 | 採用前に確認する点 |
|---|---|---|
| Cognitoの認可ファサード | 許可したCIMD URLをCognito app clientへ対応付け、Cognito発行tokenを検証する。同じpoolの`sub`を直接維持できる | AWSサンプルは直接callbackのためRFC 9207の`iss`を返せず、ChatGPTでは接続固有callbackを使う。動的loopback portにも非対応。サンプルを本番品質とみなさずレビューする |
| 既存OAuth broker | Cognitoを上流に使い、MCP向けtokenを発行する。検証済みの上流issuerと`sub`をPALS ownerへ対応付ける | 署名鍵、暗号化した永続token保存、refresh rotation、撤回、権限の縮小、同意のtransaction bindingが必要。FastMCP OAuthProxyはCIMDを扱うが、PALSへの適合は未検証。[公式資料](https://gofastmcp.com/servers/auth/oauth-proxy) |

両方式を混ぜない。認可ファサードでは、discoveryのAS issuerとCognito token issuerを別設定として固定する。brokerでは、検証したbroker tokenと上流IDの対応を根拠にownerを決める。外部入力のowner、メール一致、未検証JWTで同一アカウントへ結び付けない。どちらでも新しい利用枠やStripe契約を作らない。

クライアント識別は、CIMD URLとPALS内部の接続IDを対応付ける。認可ファサードでは、署名済みtokenのshadow app client IDから許可したCIMDへの対応も検証する。Cognitoの短いapp client IDだけを、将来すべてのクライアントの公開識別子として扱わない。対応表の更新、app clientの置換、接続解除を行っても、grantや利用上限が復活・初期化しない契約を先に定める。

解除APIは固定長の接続IDで指定し、CIMD URLをpath segmentへ直接入れない。client registryと既存grantの変更には追加migrationを使い、既存migrationの書換えでschema drift検査を回避しない。本番適用には更新した署名済みrelease admissionが必要である。

## discoveryから接続解除までを公開条件にする

| 境界 | 受け入れ条件 |
|---|---|
| Resource discovery | 未認証のHTTP要求に401と`WWW-Authenticate`の`resource_metadata`を返す。RFC 9728の`resource`は実際のMCP URLと一致し、AS issuerを明示する |
| AS discovery | RFC 8414または有効なOIDC discoveryでauthorize/token endpointとS256を広告する。CIMDの広告は取得・検査・利用経路が実装された時だけ行う |
| CIMD取得 | 初期は運用側が許可したホストの文書だけ取得する。HTTPS、DNS/IP検査、接続先の固定、redirect禁止、サイズ・時間上限でSSRFを防ぐ。HTTP cacheの期限と変更検知を実装し、古い文書を無期限に信頼しない |
| Clientとcallback | 文書の`client_id`と取得URLを完全一致で検査する。必要なJSON項目を検査し、要求callbackは文書と運用allowlistの双方に一致させる。初期のホスト型callbackにwildcardを許さない |
| Authorization | code flowとPKCE S256を必須にする。client、callback、scope、resourceと利用者の同意を同じtransactionに結び付け、CSRFとcodeの再利用を拒否する。Cognitoの上流同意だけで下流クライアントへの許可を済ませない |
| Tokenとrefresh | authorize/tokenの`resource`を検査し、MCP専用audienceへ拘束する。refreshはrotation・再利用拒否・期限・撤回を確認し、scope拡大を拒否する。Web tokenをMCP tokenへ転送しない |
| API認可 | 署名、固定issuer、期限、audience、client、scopeに加え、本人の有効grantと利用上限を要求する。CIMDの名前やtool annotationsは認可根拠にしない |
| 接続解除 | 未失効tokenでも新規操作・結果取得を止める。refreshで権限が復活しないことを確認する。認可側tokenの撤回とDB grantの解除を回復可能な手順にする |

ChatGPTの安定したcallbackを採用する場合は、RFC 9207のissuer識別を実装し、成功・エラー両方の認可応答に正しい`iss`を返す。未対応なら接続設定に表示される固有callbackとCIMD URLを使う。`authorization_response_iss_parameter_supported: true`を表示だけ追加しない。CIMDのJSONはホストが配信する文書であり、PALSがChatGPTの代理文書を作る方式ではない。

## 認証実装の完了は両ホストで判定する

認可基盤の選定、client対応表とgrantの移行、OAuth同意と設定画面の接続、refresh・撤回の実装をEXT-T02/T03の残作業へ含める。CIMD URLの不一致、callback差替え、PKCE欠落、resource差替え、AS/token issuerの混同、期限切れ、refresh再利用、解除後の再接続を拒否する試験を追加する。

実際のCognitoログインから三操作の受付まで、Claude・ChatGPTそれぞれで確認する。同じ本人を接続した時のowner・契約・残高がWebと一致する証拠も必要になる。現在の`PALS_EXTERNAL_HOST_COMPATIBILITY_VERIFIED`フラグやローカルJWT試験だけでは、これらの完了を証明できない。認証基盤は未選定であり、本番公開の無効設定を維持する。
