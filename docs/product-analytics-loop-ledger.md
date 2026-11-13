# 計測基盤の実装と検証台帳

2026年10月4日に開始。作業契約は`specs/product-analytics/`とユーザーの回答である。ログイン後のみ、途中離脱と再利用率の両方、行動イベントの無期限保存を採用した。既存LLM台帳の保持規約は変更しない。本番リリースは今回の作業に含めない。

開始時のHEADは親`818795e87fecf74c72a945336061e8b44f25cada`、API`c0062c38eb6bef3b470cb827a2ded869700fd051`、agent`e4814d0a052126efa218cc4ecd19adad80447d97`、web`07505884bb5388d3d92f51619ab3e9313cc10cde`。変更は未コミットの作業差分として残した。既存・並行作業の変更はstage・commit・resetしていない。

| 周回 | 発見・変更 | 検証・次の判断 |
|---|---|---|
| 1 | 既存の実トークン台帳を確認。説明・追加回答を補足し、行動分析を評価用Langfuseから分離した。 | 初期のagent単体69件が成功。DB検証は設定不足で5件skipとなったため、既存PostgreSQLを使う検証へ進んだ。 |
| 2 | 二重加算、追加質問の完了扱い、過去の観測期間に後日の行動が混ざる集計、欠落sourceの合計表示を修正。結果閲覧を既読管理から分けた。 | 実DBで取込・集計・保持を検証。独立レビューで隔離reviewerの使用量とモーダル背面の閲覧判定に不足が見つかり、対象を絞って追加修正した。 |
| 初回の追加修正 | 既存のreviewer専用認証で計測を追加。モーダル背面の閲覧を除外。不正DSNの秘密値がCLIに出ないよう修正。スキーマの権限・所有者の変更も検知する。 | 最終の実DB結合34件が成功。初回結合の1件失敗はfixtureの時刻評価順が原因で、同一statement時刻へ統一して解消。productionの制約は変更していない。 |

分担はagent/API補足台帳、web計測、内部集計CLI、親の取込・移行・仕様・実DB検証に分けた。API/agentの追加reviewer経路は別担当が読み取りで再レビューし、修正を要する指摘はなかった。各担当の変更は親が現在のコードと結合結果で確認した。

## 固定した実装

行動イベントSQLのSHA256は`298649b327c80a7b85e06bb4e8306b23ee3015ac2701b2dd8e8408b64f65a42c`、補足LLM台帳SQLは`885bfc4538f3c146d09c08bdbb0e54c1c2e1cb0187f60f5353255af37922f02c`である。それぞれのmanifestと一致する。

初回検証時の主要15ソースの集約SHA256は`7fb210781b33d1a3f56b478d5db03218a8d289e91e603384a1ae6646fb8a831d`。次のパスを辞書順に並べ、各`path UTF-8 + NUL + file bytes + NUL`を順にハッシュした。これは記載したソースの固定値であり、並行作業を含む全差分の固定値ではない。

- APIの`app/domain/product_analytics.py`、`app/api/routes/product_events.py`。
- APIの`app/release/`内の`product_analytics_migration.py`、`product_analytics_report.py`、`supplemental_usage_migration.py`。
- APIの`app/infrastructure/repositories/`内の`product_analytics.py`、`product_analytics_reports.py`、`supplemental_usage.py`。
- webの`lib/productAnalytics.ts`、`hooks/useProofResultViewport.ts`、`components/ProductAnalytics.tsx`。
- agentの`pals_agent/`内の`usage.py`、`api_client.py`、`worker.py`、`recipe_semantic_reviewer.py`。

## 初回の検証結果

実DBは既存のPostgreSQL 16.14、ブラウザは既存のChromium 149を再利用した。専用DBは各fixtureが作成・削除し、ブラウザと一時HTTP serverは終了済み。アプリ・コンテナの複製や本番データの変更は行っていない。

| 要件・リスク | 現在の証拠 | 範囲 |
|---|---|---|
| ANA-001–003、008–009：永続化・閉じた入力・分離 | `test_product_analytics.py`実DB11件成功。所有権、並行再送、競合、毎分制限、秘密鍵、構造・権限・所有者変更、実runtime roleのUPDATE/DELETE拒否を確認。 | Cognitoの署名検証は既存の境界として分離。HTTP試験は実repository/DBを使用。 |
| ANA-004–007：離脱・再利用・課金・使用量 | reportsの単体23件・実DB13件成功。分母、成熟期間、観測時刻、無料付与、欠落、未知価格、明細ページングを確認。 | 過去の状態遷移時刻は既存の更新時刻で判断できる範囲に限定。 |
| ANA-007–008：補足使用量・保持 | supplemental実DB7件、reviewer実DB3件成功。agent58件、API関連単体23件成功。 | reviewer認証・DB束縛は実経路。外部LLM providerは境界として分離。 |
| ANA-001、003：web接続・閲覧 | 影響範囲7ファイル101件、typecheck、lintが成功。native smokeは実hook・transport・React・IntersectionObserver/MutationObserverで成功。 | 画面外、モーダル、解除、detach、重複、アカウント変更を確認。認証snapshotとHTTPは隔離した試験境界。 |
| 閉じた契約と回帰 | APIの取込・reports・supplemental・旧analytics routeの51件成功。Ruff、mypy、親と3実装repoのdiff検査が成功。 | スキップを成功件数に含めていない。 |

最終DB結合はAPIで`PALS_TEST_POSTGRES_URL`を設定し、次の4ファイルをまとめて実行した。作業時は秘密値を表示しない一時runnerを用いた。

```sh
.venv/bin/python -m pytest tests/integration/test_product_analytics.py \
  tests/integration/test_product_analytics_reports.py \
  tests/integration/test_supplemental_usage.py tests/integration/test_reviewer_usage.py
```

agentの58件は次のコマンドで成功した。

```sh
.venv/bin/pytest -q tests/unit/test_recipe_semantic_reviewer.py \
  tests/unit/test_supplemental_usage.py tests/unit/test_usage_reporting.py tests/unit/test_openai.py
```

APIの23件は`tests/unit/test_supplemental_usage.py`と`tests/unit/test_dedicated_semantic_reviewer.py`を同時に実行した結果である。単体検査の件数には重なりがあるため、全件数へ加算しない。

webは`npx vitest run`で、`tests/unit/`内のproduct-analytics、product-analytics-wiring、use-proof-requests、legacy-chat-archive、proof-explanationの5ファイル90件と、proof-submission-idempotency、use-proof-explanationの2ファイル11件が成功した。native smokeの再実行は`node tests/native/product-analytics-smoke.mjs`を使う。

構成レビューは`review-architecture-integrity`からFastAPIとNext.jsを選択した。FastAPI 0.140.2 / Starlette 1.3.1 / Pydantic 2.13.4 / psycopg 3.3.4では、取込の同期DB操作をthread poolへ渡し、接続・commit/rollbackはrepositoryが所有する。Next.js 16.2.9 / React 19.2.7では、server layoutから小さなclient計測を接続し、認証世代で送信を中止する。移行と集計はrelease CLIに置き、公開APIには内部集計を追加していない。[Next.js公式の境界説明](https://nextjs.org/docs/app/getting-started/server-and-client-components)と照合した。

## 未検証の範囲と有効化

ローカルで保存・集計・ブラウザ計測を検証した。本番リリース全体の完了判定は、以下の外部条件が揃うまで保留する。

- 本番の署名済み基盤、DB権限、秘密鍵、リリース手順での移行・起動は未実施。
- 実Cognitoから実APIへ至る一連の利用経路、実OpenAI使用量と請求書の照合は未検証。
- headless Chromiumでは別タブもvisibleとなったため、ネイティブのbackground visibilityは未検証。単体ではvisibility判定を確認している。
- usageが返らない呼び出しや通信障害による欠落は集計で不明として扱う。既存の状態履歴や過去の初回購入を復元しない。

次の作業は[運用手順](product-analytics-operations.md)に従う秘密変数とTerraformの収集フラグの設定、webの再ビルド、通常リリースである。移行と定期保持処理は既存の運用経路へ接続済み。収集の初期設定は無効のままにした。

日本語文書はnatural-japaneseとyomiyasuを併用して検査した。主述・接続・意味の増減を確認し、技術要件の精度を優先した。文長の均一さや、請求書と集計を区別する否定表現への候補は、意味を維持するため残す。台帳の箇条書き比率への候補も、パスと未検証項目を照合しやすい形として維持した。

## 通常リリースへの接続と再検証

ユーザーの「実装せよ」を受け、保存・集計だけでなく通常の運用経路を再確認した。新規タスク作成の計測が追加回答・再試行でも加算される点を修正した。補足台帳の移行と保持処理、webのビルド時フラグの接続漏れも実装した。infraの開始時HEADは`063dfece859b05895a33c1938579cc0bf20fb3b3`。

既存のcanonical releaseが成功した後、同じreleaseコンテナで`product_analytics_release --apply`を実行する。補足台帳はformal機能が有効なら収集フラグに関係なく移行する。行動イベントの移行とHMAC鍵の取得は収集有効時に行い、実runtime roleの権限を確認してから起動へ進む。既存のregistryとmanifestは変更していない。

日次backupにある既存のbilling保持処理へ、補足台帳の保持処理を同一トランザクションで追加した。補足namespaceが存在しなければ従来の処理を続ける。namespaceが存在して関数欠落などがあれば全体をロールバックし、backupも進めない。行動イベントは削除しない。

Terraformの`product_analytics_enabled`は初期値falseで、API・release環境とwebイメージのbuild argumentへ渡す。HMAC鍵はAPI・releaseだけへ渡す。旧Terraform stateに出力がない場合、publisherはfalseを使う。不正な型はbuild前に拒否する。

| 検証 | 結果と境界 |
|---|---|
| API単体・回帰 | 取込、集計、補足台帳、子release、既存production release、analytics routeの66件成功。新規・変更したreleaseファイルのRuffとmypyも成功。 |
| 実DB結合 | 既存4ファイル34件と新規release5件をまとめて実行し、39件成功。制限した実runtime roleの保存・preflight、再移行、保持処理の再実行、部分破損時のbilling削除のロールバックを確認。 |
| web修正範囲 | 4ファイル57件、typecheck、対象lintが成功。追加回答・再試行が作成成功イベントを送らない回帰2件を追加し、修正前の失敗と修正後の成功を確認。 |
| infra | host template、build flag、既存worker境界の21件成功。実Terraformのtemplate展開とBash構文、jqの型拒否、Dockerfileのフラグ条件を確認。Terraform validate・fmt、production cost boundaryも成功。Docker imageのbuild・pushとAWS適用は未実施。 |
| 独立レビュー | API子release・preflightとinfraの秘密鍵・移行・保持処理を別担当が読み取りで確認。修正を要する指摘なし。web build flagの差分は親が確認した。 |

最新の実DB結合は前掲コマンドへ`tests/integration/test_product_analytics_release.py`を追加して実行した。試験DBと所有した試験roleはfixtureで削除し、既存コンテナを再利用した。秘密値を保持する一時ファイルは作成していない。

全体検査の制限も残す。web全体lintは並行作業中の`hooks/useGuestChat.ts`の`no-unused-expressions`と`exhaustive-deps`で失敗した。分析機能の対象lintは成功している。既存の`full_runtime_database` fixtureを使う試験は、子releaseへ到達する前のcanonical token-accounting gateでsetupに失敗した。その基盤の全経路を成功とは扱わず、今回の結合では実canonical SQL・closed foundationと制限した専用roleを持つfixtureで対象機能を検証した。旧fixtureとproduction側の制約は変更していない。

再検証後の24ソースの集約SHA256は`9b5833f448baab69a71c5197c2d9b382b99b27e253ea01150d3aa36181b9d4b8`。辞書順のrepo相対パス、NUL、本文、NULを順にハッシュした。初回の15ソースに、APIの`app/release/product_analytics_release.py`、webの`hooks/useProofRequests.ts`と`Dockerfile`、infraの`terraform/production/`内の`variables.tf`・`compute.tf`・`locals.tf`・`outputs.tf`・`templates/host-user-data.sh.tftpl`、infraの`scripts/production-publish-images.sh`を加えた固定値である。全差分の固定値ではない。
