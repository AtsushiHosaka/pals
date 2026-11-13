# PALSの証明生成・Lean検証・説明をClaude・ChatGPTから使う案

2026-10-04作成の開発者向け設計案。後続実装と実認証設定は[接続確認の記録](cimd-connection-evidence-2026-10-04.md)を参照する。両ホストへの実plugin導入と公開は未完了である。

**ChatGPT・Claudeのpluginから、証明生成・Lean検証・Lean証明の説明を使える構成にする**。三つを分ければ、利用者も外部AIも依頼する処理を選びやすい。PALSが証拠と利用量を管理し、Web・Claude・ChatGPTを同じアカウントと残高につなぐ。MCPはplugin内部の通信と他AI向けの直接接続に使う。

| 主なツール | 入力 | 返すもの |
|---|---|---|
| `pals_generate_proof` | 命題と仮定 | 自然言語の証明・反証。対応する正式候補があれば自動でLean検証へ進む |
| `pals_verify_lean` | Leanコード | 受理・拒否・実行失敗と、正確な型・環境・公理の証拠 |
| `pals_explain_lean` | Leanコード、または検証済み成果物 | 元の証明に対応する自然言語の説明と独立QA |

生成モードは初期APIの選択項目にしない。Vector DBは候補を探す入口に使い、対応する命題・仮定・版・正式候補を厳密に確認した場合に検証へ進める。検索スコアや「正しそう」という判断だけでは、形式保証は付けられない。正式候補の検証に失敗した場合は、その失敗を返す。

## 連携・ログイン・AIの利用枠は別々に設計する

| 利用形態 | AIの推論を実行する場所 | PALSが管理するもの | 初期案での扱い |
|---|---|---|---|
| Claude・ChatGPTにPALS pluginを追加する | 会話の推論はホスト。依頼された三操作はPALS | 本人確認、三操作、保存、利用制限 | 主な提供形態 |
| PALSに証明生成を頼む | PALSのworkerと契約済みモデルAPI | 全工程と既存のPALS会計 | 初期設計に含む。全工程会計を接続して提供 |
| ChatGPTアカウントでPALSにログインする | ログインだけでは推論しない | 既存アカウントとの明示的な紐付け | 初期案に必須ではない |
| 利用者のAI契約をPALS内の推論に使う | 対応する専用認証・推論経路 | 契約の適用条件、鍵の扱い、別の原価区分 | 条件を確認して別途検討 |

ユーザーの追加指示により、両ホストの主導線をpluginの追加とPALSアカウント連携へ変更した。共通のスキルとツール契約を配布パッケージへまとめ、直接MCP登録は他AI向け互換経路として残す。形式と公開条件は[plugin配布設計](../specs/external-lean-integration/plugins.md)に記録する。[OpenAIのplugin構成](https://developers.openai.com/plugins/concepts/plugins)、[Claudeのplugin提供](https://claude.com/blog/build-plugins-for-claude)。

「自分のChatGPT契約でPALS内のAIを使う」方向にも余地はある。公式のSign in with ChatGPTは、対象ユーザー・対象アプリについて推論の利用枠を扱うが、有料・リモート提供アプリは参加条件の確認が必要になる。公開OSSの `pals-agent` にローカル利用経路を設ける案と、有料のPALSサービスを分けて評価する。[Sign in with ChatGPT](https://developers.openai.com/siwc/quickstart)、[対象アプリと利用枠](https://developers.openai.com/siwc/token-sharing-open-source)。

Claudeの通常APIは会話用の契約と別の課金になる。一方、Agent SDKの契約利用には別の公式経路があり、確認した資料ではSDKの料金変更が停止された旨も記載されている。これをPALSの共用サーバーへ利用者の認証情報を預ける根拠にはしない。[通常APIの課金](https://support.claude.com/en/articles/9876003-i-have-a-paid-claude-subscription-pro-max-team-or-enterprise-plans-why-do-i-have-to-pay-separately-to-use-the-claude-api-and-console)、[Agent SDKの現行案内](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan)。

## 既存実装には、外部からの検証受付が足りない

調査ではMCPサーバーは見つからなかった。現在の `proof_jobs` 作成はPALSの生成を起動するもので、外部Leanコードの検証だけを受け付けるAPIではない。内部verifierはmTLSで保護され、API reconcilerからのみ利用する構成である。

自然言語の証明生成には独立QA付きの既存経路がある。Leanの説明も既存generatorとreviewerを再利用できるが、検証済みsourceへの結合が必要になる。課金にも差がある。USDの新会計は通常回答の `proof_requests` に結び付いており、正式なLeanジョブを同じ会計で処理する機能は未接続である。`proof_requests` の結果は `llm_assessed` であり、Leanの証拠として表示できない。具体的なコード位置は[設計書](../specs/external-lean-integration/design.md)に記載した。

## 既存料金を維持し、同じ利用トークン残高から精算する

ユーザーの回答により、Web・Claude・ChatGPTの利用を同じPALSプラン・残高に合算する方針を確定した。Cognitoの `sub` で識別するPALSアカウントを使い、Claude用・ChatGPT用の新しいStripe契約は作らない。連携を解除してもPALSの契約は解約しない。

Leanだけを検証する処理にはモデルの推論費用がないが、計算機の費用はかかる。既存の利用トークン換算式はモデル原価を基準としているため、検証の計算資源を表す重みを追加する。これは料金を決めたことにはならず、係数と上限は実測後に固定する。

| 処理 | 月額・契約 | 利用の管理 |
|---|---|---|
| 外部AIが生成し、PALSが検証する | 既存を維持 | 検証に必要な資源だけを利用トークンへ換算し、共通残高から予約・精算 |
| 命題から証明を生成する | 既存を維持 | 検索・生成・独立QAと、自動分岐で実行した検証・説明を一つの上限内で精算 |
| Lean証明を説明する | 既存を維持 | 説明・独立QAと必要な新規検証を精算。所有する有効な検証済み成果物なら再検証しない |

開始前に最大消費量を表示し、成功時に実績を一度だけ精算する。既存方針に合わせて失敗は顧客消費ゼロとするが、失敗も実行制限には数える。タイムアウト・入力サイズ・同時実行・試行量を拘束し、連続する無料の失敗で計算資源を使い切らせない。結果の再取得は追加消費しない。残高不足時は停止する。生成時の自動分岐も開始前に示した上限を超えない。

**未確定:** 検証資源の換算係数と試行上限。現行のlegacy/無償Pro/Freeの回数を利用トークンへ自動変換しない。各会計への対応が確認できるまで、未対応アカウントには理由を表示する。

## 正しさの表示が、この連携の価値を決める

Leanが受理するのは形式化された命題であり、会話の数学的な意図との一致は別に確かめる必要がある。結果にはコードのハッシュ、検証環境、対象命題、許可した公理への依存を付ける。Leanが受理した事実、形式命題の一致、自然言語との対応レビュー、説明の独立QAを分けて返す。自然言語レビューをLeanの保証へ読み替えない。

タイムアウトやコンパイル失敗を「命題が偽」と表示しない。また、ChatGPT・Claudeが結果を要約する際に根拠を落とさないよう、ツール説明と構造化結果の両方で証拠の範囲を明示する。

## 試作で確かめるべきこと

まず既存Cognitoとホスト別の登録済みOAuth clientを使う。実際のdiscovery、PKCE、対象APIを示す `aud`、更新・解除が両ホストで成立するか確かめる。対応が成立しなければ、Cognitoをログイン元にする既存OAuth基盤を評価する。互換性を確認する前に認証基盤を増やす理由はない。[MCPの認可仕様](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)、[Cognitoのresource binding](https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools-define-resource-servers.html)。

三操作のAPIと自動分岐、実モデルと独立QA、所有者ごとの結果取得、切断後の再取得、全工程会計と同時受付、改ざんされた証拠の拒否を確認する。両ホストの実接続を含むT11の条件を満たしてから、小規模な利用試験へ進める。ツール契約・受け入れ条件・担当リポジトリは、[ツール契約](../specs/external-lean-integration/tools.md)、[要件](../specs/external-lean-integration/requirements.md)、[設計](../specs/external-lean-integration/design.md)、[実装タスク](../specs/external-lean-integration/tasks.md)にまとめた。
