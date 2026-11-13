# CIMDの実認証設定と接続確認

2026-10-04、PALS開発・配備担当向け。実AWSにClaude・ChatGPT用の認証設定を追加した。専用clientの認可要求はCognitoログインへ進む。通常Web/APIの公開は完了したが、ChatGPTからPALSへの接続完了は未確認で、Mac miniへの署名付き配備とCIMD経路の公開が残っている。

## 既存poolを使い、専用clientを追加した

| 項目 | 実環境で確認した値 |
|---|---|
| AWS account / region | `828786775577` / `ap-northeast-1` |
| 既存Cognito pool | `ap-northeast-1_CnwrhavzI` |
| Cognitoログインorigin | `https://pals-mini-828786775577.auth.ap-northeast-1.amazoncognito.com` |
| PALS認可サーバーorigin | `https://api.palschat.site` |
| MCP resource | `https://api.palschat.site/mcp` |
| Claude専用public client | `5ntptk35gl2o4sbhfusf5h0jn0` |
| ChatGPT専用public client | `452lgvs237e1r2ghmabubfhfb7` |
| 既存Web client | `4u13065h7ai6d7f6j8km19k7uc`。変更していない |

ChatGPTの設定画面でcallback `https://chatgpt.com/connector/oauth/x9i-KSQskPP4` を取得した。対応するCIMD文書は `https://chatgpt.com/oauth/x9i-KSQskPP4/client.json` である。実装のDNS・TLS検査を通して取得し、文書内のcallbackとの一致を確認した。設定ダイアログは作り直していない。

最初の作成では、MCP用resource serverの追加後、client作成が `FeatureUnavailableInTierException` で止まった。既存poolがLiteであり、refresh tokenのローテーションはEssentials以上の機能だった。ユーザーの明示許可を受けてEssentialsへ変更し、専用clientの作成を再実行した。変更前の更新可能設定を保持して送信し、変更後にtierと更新時刻以外の既存フィールドが一致することを確認した。

AWSの認証料金tierは変更した。PALSのプランと残高の仕組みは変更していない。直接ログインの無料枠は月10,000アクティブユーザーで、組織内で合算される。[AWS料金](https://aws.amazon.com/cognito/pricing/)、[ローテーションの対応tier](https://aws.amazon.com/about-aws/whats-new/2025/04/amazon-cognito-refresh-token-rotation/)

専用clientはpublic clientで、認可コード、S256、access token 900秒、refresh token 86,400秒、ローテーション有効・猶予0秒、失効有効を設定した。MCP resourceの7 scopesを登録した。ログインdomainはmanaged login version 1のままで、brandingの追加は不要だった。

Mini API roleの `pals-cimd-native-inspection` はCognito設定検査の読み取り専用policyである。clientとbrandingのDescribeは同じpool、domainのDescribeは東京regionに限定した。既存の `pals-mini-approved-minimum` は変更していない。

## 接続確認のトークンではツールを実行できない

接続確認では `PALS_CIMD_ENABLED=true`、`PALS_CIMD_CONNECTION_VERIFICATION=true`、`PALS_EXTERNAL_ENABLED=false` を明示する。外部ツールを有効にした状態との併用は起動時とMCP処理で拒否する。

認可とrefresh familyの用途はDBに `connection_check` として保存する。署名済みJWTとaccess bindingを検査した後、初期化・ping・一覧を返す。`tools/call` は全て `external_connection_check_only` で拒否し、provider、worker、外部ツールserviceを呼ばない。実行用の `tool_access` へ切り替えても、このトークンは受理されない。

## native設定と実DBは確認済み、ホストのcode交換は未確認

| 検証 | 結果と範囲 |
|---|---|
| 実CIMD文書取得 | Claudeと今回のChatGPT文書を実HTTPSで取得し、callback一致を確認 |
| APIのCognito起動検査 | 実domainと両専用clientをSSO profile、続いて既存Mini API roleの15分一時セッションで検査して成功。Miniホスト起動は未確認 |
| native認可endpoint | 両clientのS256・resource・scope付き要求が302で `/login` へ進み、clientとcallbackを保持 |
| 用途別DBとMCP | 実PostgreSQLとRS256で認可用途保存、接続応答、全ツール拒否、用途間の再利用拒否を確認 |
| 共有会計への影響 | DB統合7件が通過。接続試験の前後で会計と外部ツールの全行が一致 |
| API認証の回帰 | 契約95件、service25件、接続経路33件、構成と同意説明6件が通過。変更した5 sourceのRuff・mypy通過 |
| 公開接続 | 通常Web/APIのDNS・Tunnel公開と外部13probe成功の報告を受領。こちらから公開APIのASとprotected-resource metadataをGETし、両方404を確認。CIMD経路の公開とChatGPTのOAuth discoveryは未成功 |

Cognitoログイン、認可コード交換、refresh更新、ホスト接続完了はまだ試験していない。native endpointの302やローカルDB試験は、その代わりに使わない。

最終の実PostgreSQL統合試験は35件が通過し、実Docker条件を明示的に有効にする2件はskipだった。本番Miniの正常系を通過した結果としては扱わない。

公開担当はDNS・Tunnel、Mini担当は稼働環境を受け持つ。CIMDの追加経路は公開担当がexact pathのallowlist案にまとめた。本人の初回パスワード設定は通常Web側で調査中で、ChatGPTの新規接続の同意には本人の確認が必要である。署名済み親リリースと既存会計を保持した追加配備が済んだら、保持しているChatGPT設定でdiscoveryを再試行し、実OAuthとMCP応答を確認する。

Miniの現行API `c0062c38eb6bef3b470cb827a2ded869700fd051` にCIMD関連34差分を重ねた受渡しソースで、266単体試験が通過した。任意の実HTTPS試験2件はskipである。無関係な作業変更を除いたソースは、既存の非公開・versioning有効S3 bucketへ新規objectとして保存し、サーバー側SHA-256を照合した。Miniへversionを固定した取得先と[追加配備手順](cimd-mini-release-handoff-2026-10-04.md)を送った。実Miniへの配備完了は未確認である。

配備ソースのSHA-256は `c4c00b242f0bfad582b0394c90011263e19fdf56e8b3aec142df94228edcd204`、受渡しアーカイブのSHA-256は `5d05c5f40b677aa3d38894966a26bcb8376be8ccb797df9984e52a817b4dae0d` である。署名付きchildの実Miniインストールと同じcontainer IDでの正常起動は確認できていない。

Mini担当から、通常公開の親チャット `01a0f2f3-4df1-717a-9975-37e71d9e9008` の指示により、CIMDの取得・buildを保留しているとの報告を受領した。通常ログイン・E2Eとの競合が理由で、再開には親側で開始時点の調整が必要と報告された。S3取得は未試行であり、権限エラーが起きたという意味ではない。

通常公開の実行報告を受けた後、Mini担当は稼働中のバックアップ、別DBへの復元、再起動を進めている。通常公開の追加E2Eを前提にする待機条件は解除されたと公開担当から報告されたが、CIMD取得・buildの保留解除は未確認である。Miniには追加配備の開始時点を親と再調整するよう連絡した。

その後のユーザー指示で、ChatGPT・Claude双方の主導線をplugin導入へ変更した。[配布設計](../specs/external-lean-integration/plugins.md)に従い、共通MCP/CIMDを維持してpluginパッケージを追加する。開発用のMCP接続画面だけでpluginの導入完了とは扱わない。

専用clientの追加と再確認には `pals-scripts/provision-cimd-clients.py` を使った。既定は読み取りのplanで、`--apply` は不足するresourceと専用clientだけを作る。poolの料金変更やIAM変更を自動実行しない。実DB試験は既存PostgreSQLの使い捨てdatabaseを使い、本番DBを変更していない。秘密値、トークン、接続文字列、認可コードは本記録に保存していない。
