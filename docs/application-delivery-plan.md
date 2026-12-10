# PALSのアプリ配備を独立させる計画

状態は作業案。担当と進捗は [#592](https://github.com/AtsushiHosaka/pals/issues/592) に記録する。現行の本番切替には[リリース契約](release-reliability-policy.md)を適用する。

## 小中規模チームの事例

| 事例 | 仕組み | PALSで使う考え方 |
| --- | --- | --- |
| Felt | PRごとの検証環境、テストの並列実行、GitHubのマージキュー、mainからの配備。チームは1日10回以上の配備を報告。 | 正常系は毎回同じ入口で実行し、レビュー前に変更を検証する。[Feltの技術責任者による報告](https://render.com/blog/felt-deploying) |
| 37signals | GitHub Actionsとコンテナ配備を採用。Kamalは新版の応答を確かめてから旧版への通信を切り替え、旧版のハッシュ付き静的ファイルも保持できる。 | 現行EC2で新版を先に起動し、プロキシで切り替える方法を検証する。[37signalsの技術記事](https://dev.37signals.com/bringing-our-apps-back-home/) · [Kamalの配備手順](https://kamal-deploy.org/docs/commands/deploy/) · [静的ファイルの保持](https://kamal-deploy.org/docs/configuration/overview/#asset-path) |
| ECSの標準機能 | タスクの新旧併存とヘルスチェックをマネージドで扱う。Fargateでは特権コンテナやホストへのアクセスに制約がある。 | Webの運用を委ねる比較案。既存EC2の費用判断と、Lean実行に必要な分離を確認してから採否を決める。[ECSのローリング更新](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-type-ecs.html) · [Fargateの実行制約](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-security-considerations.html) |

PALSでは、既存の[単一ロールのイメージ公開処理](https://github.com/AtsushiHosaka/pals-infra/blob/98dcc7d/host/private-runtime/IMAGE_PUBLICATION.md#L331-L365)をCIから呼べる形にする。レビュー済みのソースから生成したイメージをダイジェストで固定し、検証・昇格・復旧で参照する。公開処理と配備の権限を分け、AWS操作にはGitHubの対象ブランチまたはEnvironmentに限定した短命OIDCを使う。通常の実行に必要な操作と、IAM・経路・DBを変える操作は権限を分ける。[GitHubのAWS OIDC契約](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)

## Webから独立配備を始める

Webの公開URLとCognitoの接続先を保持し、APIのURL・データベース・ジョブ処理を現行側で運用する。新版Webを別のターゲットで起動し、ヘルスと実画面のアセットを検証してから経路を切り替える。本番で新旧を分ける前に、試験経路のアクセス制御、SSR、既存セッション、共有ページとOG画像、旧タブの静的ファイルを確かめる。旧版で受付を再開できる時間を設け、公開後の確認が失敗したら互換性を確認済みの旧ダイジェストに戻す。切替前の検査が失敗した場合は旧版で受付を続ける。

現行のCaddyとホストの検証契約は署名済みのWebコンテナを固定している。実際に通信を受けたWebのダイジェスト、公開設定、ブラウザーが取得したアセットを検証する仕組みをWeb単位でレビューし、既存スナップショットと復旧手順の両方から同じ対象を読めるようにする。既存ALBのホスト別ルールとWeb用ターゲットを候補とし、ホスト追加費用と既存EC2に同居する場合のCPU・メモリ余裕を比較する。既存タブのアセットは両版を一定期間配信する。Next.jsの `deploymentId` はバージョン差の検出に使い、アセットの提供はサーバー側で扱う。[現行のALB設定](https://github.com/AtsushiHosaka/pals-infra/blob/98dcc7d/terraform/production/private_network.tf#L331-L363) · [本番受入契約](release-acceptance-runner.md) · [Next.jsのバージョン管理](https://nextjs.org/docs/app/api-reference/config/next-config-js/deploymentId)

APIは、旧版と新版が同じDB状態、API契約、キューを使えることを確認してから独立配備へ移す。現在は起動時にDBの最新承認を照合し、DB承認自体もアプリ接続の停止を要求する。役割ごとの署名、書き込み処理の排他、互換性の検査がそろうまで、APIは現行の正規切替を使う。互換性を壊すスキーマ変更は、旧版と共存する変更、データ移行、旧形式の廃止の順に分ける。[APIの起動検査](https://github.com/AtsushiHosaka/pals-api/blob/fe339f1/app/release/cloud_restore_runtime.py#L133-L156) · [DB承認](https://github.com/AtsushiHosaka/pals-api/blob/fe339f1/app/release/aurora_runtime_update.py#L572-L617) · [GitLabの新旧互換性の運用](https://docs.gitlab.com/development/multi_version_compatibility/)

## seq44で判断すること

1. **いま**。隔離環境でWebの実イメージ2版を同じプロキシの背後で動かし、準備できていない新版の拒否、切替、旧版への復旧、過去のアセットの配信を測る。seq44候補のAPIは、固定した旧版・新版を実PostgreSQLで比較する。seq43の凍結対象と共有CIは実機担当の管理下に置く。
2. **seq43の受入後**。実際に受け入れた前任候補を照合する。API接続プール候補 [pals-api#163](https://github.com/AtsushiHosaka/pals-api/pull/163) で候補・署名済み復旧経路・必須CI・受入を固定する。通知窓の例外 [pals-infra#504](https://github.com/AtsushiHosaka/pals-infra/pull/504) は実際の前任と候補の組に対して確認する。受入セッションの自動発行案は [#590](https://github.com/AtsushiHosaka/pals/pull/590)・[#591](https://github.com/AtsushiHosaka/pals/pull/591) の検証と承認を使う。
3. **採用判断**。新方式をseq44に含めるには、隔離実走に加え、対象ロールの署名・公開経路・復旧・実際のブラウザー受入を承認済みの実機運用に組み込む必要がある。そこまで到達しない場合、seq44のAPI接続プールは既存の正規手順で扱い、Webは次の独立配備候補とする。

通常配備の初期目標は、イメージ検証完了から公開切替まで10分以内、配備に起因する利用者向けの5xxと定例ログイン操作は0件とする。いずれも目標値。CIの待ちと実行、公開経路の切替時間、利用者が新旧版を使える範囲、受入完了、失敗後の復旧を別々に測り、本番の実測で採用条件を見直す。
