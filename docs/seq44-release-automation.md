# seq44のリリース自動化

## seq43で時間がかかった理由

署名は配備する成果物を特定するために使う。TLS証明書と信頼ストアは接続先の身元を確かめるために使う。一時IAM権限と通知の窓は、異常時の権限残留と通知抑制を制限する。seq43では、毎回必要な設定や認証の確認が遅く、後続の証拠も同じrunの計画や期限に結び付いていた。人のログイン待ちや入力ミスで一部の証拠が期限切れになると、後続が作り直しになった。引き継ぎ記録ではrunを3回作り直し、受入セッション待ちでローカル資格確認の期限が切れた後のやり直しに約3時間を使った。[seq43の再作成の追跡](https://github.com/AtsushiHosaka/pals/issues/558)

seq43のゲートが参照した過去の本番実測では、通信先除外から再登録までの最長が1,709.172秒だった。1,500秒の当初計画では足りず、安全余裕150%を適用すると約2,564秒が必要だった。延長された窓と余裕率100%の例外は本命Aにだけ適用される。12月10日17:01 JSTの引き継ぎでは、予備候補Sの窓は1,200秒のままで、ゲートに通らなかった。現行の切替はSの合格も必須で、この組み合わせでは開始できない。[実測とseq43向けの変更](https://github.com/AtsushiHosaka/pals-infra/pull/505)

Agent CIで旧版との不要な比較を除き、該当ジョブの履歴上で約96秒を削減した。Web、API、Infraからも重複する実行を除く差分を用意した。エンドツーエンドの配備時間と利用者の停止時間はseq44で計測する。[テスト精査と計測根拠](https://github.com/AtsushiHosaka/pals/issues/595)

## 通常配備の流れ

エンジニア10人のUpflowは、PRのマージから本番までを自動化し、1日5〜10回配備している。Renderは新しいプロセスを起動し、ヘルスチェックに通ってから既存の通信を切り替える。PALSでも小さく分けられる変更は独立配備を進める。Webの独立配備は、候補のヘルスを確認してから通信先を切り替える実験を別PRで記録した。API・DB・ワーカーを同時に変える場合の停止時間を縮めるには、前任と候補がDBやキューを安全に共有できる変更手順と、通信先の切替前に新しい実行環境を起動する構成が必要になる。[Upflowの運用例](https://upflow.io/blog/inside-upflow/continuous-deployment-at-upflow)・[Renderの切替方式](https://render.com/docs/deploys#zero-downtime-deploys)・[PALSのWeb独立配備検証](https://github.com/AtsushiHosaka/pals/pull/593)

seq44の準備では、まず候補の成果物と前任の受入記録を確定し、既存の `run-heavy` でローカルリハーサルを先に実行する。Claudeの発行ツールを、専用ユーザーの受入セッションを配置する `release-run session --issuer-spec ... --apply` から呼ぶ。発行の仕様は `run.json` の `approvals.acceptance_session_issuer` に固定する。親とInfraの実装は、そのrunが署名した検証済みの組み合わせを使う。待機候補を使う場合は、既存の手順でその証拠を用意し、通常候補とは異なる専用ユーザーを使う。[Claudeの発行ツール](https://github.com/AtsushiHosaka/pals/pull/590)・[発行AWSプロファイルの対応](https://github.com/AtsushiHosaka/pals/pull/597)

署名前に `release-gate.py window-preview` をAとSそれぞれに実行できる。候補マニフェストと過去の実行記録をハッシュで指定し、計画の秒数と前任の状態を渡す。最終ゲートと同じ測定・判定関数で、通常の上限、例外の適用と実測の条件を照合する。seq43相当のテストでは、Aが通過してSが拒否される差を再現した。[Infraの実装](https://github.com/AtsushiHosaka/pals-infra/pull/506)

既存の `plan final` でレビュー対象を作り、承認したSHAを `release-run deploy-prepared` に渡す。`--apply` を付けると、署名済み候補、計画、配置済みセッション、事前リハーサルを照合してから短命の窓を作る。そのままゲート、計画に固有の軽いリハーサル、正規の切替・受入へ進む。`--apply` を付けない検査はローカルの記録を読む。切替を始めたあとに途中停止した場合は、登録済みの試行記録から復旧の要否を確かめる。

## 本番投入前に必要な確認

AWSの認証は二つの箇所に分かれる。発行ツールは専用プロファイルを指定できる。切替側の署名前ゲートと最終ゲートは、現時点で人間用SSOの更新を要求する。本番配備用のロールを定め、実際の短命資格から得たアカウント・セッションARN・必要残存時間を確かめる方式を、切替側の契約と復旧に接続する必要がある。読み取り専用のプリフライトを別途実装した。GitHub Actionsを実行元にする場合も、OIDCの信頼条件、保護された実行元、復旧に必要な権限と記録の保管を先に定める。[GitHub ActionsのAWS OIDC](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)・[AWS CLIの資格出力](https://docs.aws.amazon.com/cli/latest/reference/configure/export-credentials.html)

初回は、専用Cognitoユーザーの恒久token Proの設定、A/Sで発行したセッションの更新、本番での1回の受入、復旧で使わなくなったセッションの失効を実環境で確認する。12月10日17:10 JSTの引き継ぎではseq43を中止し、本番の切替は行わなかった。次の候補は現行本番の受入済みマニフェストから組み直す。Claudeの1,500秒案はseq43のAを前任として固定しているため、次の候補とその前任に合う設定を改めて決め、AとSの両方で実測の条件を照合する。[受入運用の方針案](https://github.com/AtsushiHosaka/pals/pull/591)・[Claudeのseq44用窓](https://github.com/AtsushiHosaka/pals-infra/pull/504)・[実装と確認状況](https://github.com/AtsushiHosaka/pals/issues/596)

実走では、承認から切替開始、通信先除外から再登録、再登録から受入、受入から片付けまでの時間を記録する。承認後に求めたオーナー操作の回数と、再作成したrunの数をあわせて記録する。

## 2026-12-10の資格プリフライト検証

専用テスト10件と既存のCognitoテスト24件がローカルで通過した。AWS CLI 2.35.11とboto3 1.35.99を使い、合成したプロファイルからSDKに渡る資格情報と公式リージョン別STSエンドポイントの指定を確認した。STSの応答はスタブを使用し、実AWSへの通信は行っていない。
