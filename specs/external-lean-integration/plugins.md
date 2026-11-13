# ChatGPT・ClaudeはpluginからPALSへ連携する

2026-10-04。ユーザーの追加指示を反映した配布設計。両ホストのplugin追加を主導線とし、MCP URLの直接登録は他AIエージェント向け互換経路として残す。EXT-001、016とEXT-T15、T16に対応する。

## pluginに操作のスキルと接続設定をまとめる

利用者はホストでPALS pluginを追加し、OAuth画面から既存PALSアカウントを連携する。命題からの証明生成、Lean検証、検証済みLeanの説明を共通スキルが振り分ける。見積、冪等な開始、状態取得、証拠表示をスキルに定義し、実認証・権限・会計・検証はPALSサーバーで行う。

pluginの追加は契約の購入やPALSアカウント作成を行わない。Webと同じCognito owner・プラン・残高を使う。OAuth tokenをパッケージへ埋め込まず、ホストがユーザーごとに管理する。

OpenAIの現行pluginはスキルとMCP接続をまとめる配布単位である。Anthropicもpluginを第三者連携の主な提供形態としている。MCPはplugin内部の通信に維持する。[OpenAIの構成](https://developers.openai.com/plugins/concepts/plugins)、[Anthropicのplugin提供](https://claude.com/blog/build-plugins-for-claude)

| 配布先 | パッケージ | 利用者の入口 |
|---|---|---|
| ChatGPT | portable `plugin.json`、`mcp.json`、共通 `skills/` | pluginの導入。公開directory掲載には登録と審査を別途行う |
| Claude | `.claude-plugin/plugin.json`、`.mcp.json`、共通 `skills/` | CustomizeのPluginsから追加。remote接続とOAuthをホストで連携する |
| 他AIエージェント | 共通HTTPS MCPとdiscovery | クライアント側でMCPを直接登録する |

形式の詳細は[OpenAIのパッケージ仕様](https://developers.openai.com/plugins/build/plugins)、[Claudeのplugin作成](https://claude.com/docs/plugins/build)に従う。登録済みserver ID、callback、配布ライセンス、公開済みの規約URLを推測で埋めない。

## 配布準備と実導入を別々に検証する

実装ソースは親リポジトリの `pals-plugins/` に置く。共通スキルを一つのソースで管理し、`pals-scripts/build-pals-plugins.py` が各ホストのアーカイブへコピーする。APIやverifierの別instanceは作らない。アーカイブの検査はmanifest・参照・内容・hashの確認であり、実ホストの受理やOAuth成功を証明しない。

現在のAPI配備は接続確認専用であり、全 `tools/call` を拒否する。スキルやmanifestを追加しても、未承認の実行gateを解除しない。利用者への機能説明とstarter promptは、実行可能な状態を確認してから公開する。

公開前には、ホストごとの実plugin導入、本人のOAuth、選択されるスキルとツール、同じowner・残高、三操作と保存結果を確認する。ChatGPTの開発用MCP追加ダイアログだけでplugin配布を完了扱いにしない。Claude CodeやCoworkのローカル認証を、Claude chatの検証の代わりに使わない。

公開directoryへ申請する段階では、配布対象のソース、ライセンス、support・privacy・terms、アイコン、実演、試験結果を揃える。ホストの実登録・審査・掲載が済むまで、導入リンクや「公開済み」の表示を出さない。
