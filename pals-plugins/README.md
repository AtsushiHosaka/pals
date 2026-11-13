# PALSをChatGPT・Claudeのpluginとして配布する

2026-10-04。PALSの配布担当向け。ChatGPT・Claudeではpluginの追加とPALSアカウント連携を主導線にする。MCPの直接登録は他AIエージェント向けに残す。

## 共通スキルから両ホストのパッケージを作る

`skills/pals-math/` は証明生成・Lean検証・説明の共通スキルである。見積、開始、同じkeyでの再送、状態取得、証拠と利用状態の表示を定義する。ホスト別manifestとremote接続設定は `chatgpt/`、`claude/` に置く。

親リポジトリで、未使用の出力先を指定する。

```sh
python3 pals-scripts/build-pals-plugins.py --output-dir /tmp/pals-plugin-preview
```

builderはChatGPT用 `.zip` とClaude用 `.plugin` を作る。各アーカイブのrootにmanifestと接続設定、`skills/` を置く。既存の出力は上書きしない。ソース照合、アーカイブの内容検査、SHA-256の計算を行う。API、DB、credential、ローカル実行プログラムは同梱しない。

## 導入試験とdirectory公開を進める

ClaudeはCustomizeのPluginsからUpload pluginを使い、パッケージを追加する。接続はpluginのConnectorsタブで連携する手順が公式に案内されている。PALSでの実導入は未試験である。[Claudeの構成・試験](https://claude.com/docs/plugins/build)

ChatGPT用はportable Agent Plugins形式である。開発用MCP接続、パッケージの導入試験、directory公開を個別に確認する。登録済みserver IDを推測して埋め込まず、公開申請先で実接続とmetadataを確認する。[OpenAIの配布形式](https://developers.openai.com/plugins/build/plugins)、[接続と試験](https://developers.openai.com/plugins/deploy/connect-chatgpt)

新規アクセスの同意は実操作の直前に本人へ確認し、パスワードの設定・変更は本人が行う。一般利用者へ開発者向けURLやclient IDの手動設定を主な導入手順として案内しない。

## 現在はパッケージ検査まで完了している

| 確認 | 結果 |
|---|---|
| ChatGPTのmanifestとMCP設定 | 公式JSON Schema検査に合格 |
| ClaudeのmanifestとMCP設定 | JSON・項目制約・remote接続先の検査に合格。既存CLIの公式validatorは無応答で中断し、合格扱いにしていない |
| 共通スキル | frontmatter・相対参照を検査。実API契約との独立レビューで、scopeと未完了結果の表示を修正 |
| builder | 内容照合、両ホストの2回のbuildで同じhash、既存出力の保護を確認 |
| 実ホスト導入・OAuth | 未確認 |
| directory公開 | 未申請・未掲載 |

配備予定APIは接続確認専用で、全ツール実行を拒否する。pluginのスキルや説明文によって実行gateを解除しない。現在はMiniのCIMD取得・buildが通常公開との調整で保留されている。[認証と配備の記録](../docs/cimd-connection-evidence-2026-10-04.md)

公開には実行可能なAPIと両ホストの試験に加え、配布ライセンス、実際のsupport・privacy・terms等のURL、アイコン、審査用の試験・実演資料が必要である。既存の開発用callbackは保持し、公開用callback/CIMDが異なる場合はホスト表示値を取得して認証設定へ追加する。

判断が必要な配布条件は[配布設計](../specs/external-lean-integration/plugins.md)と、各ホストのREADMEに記録する。
