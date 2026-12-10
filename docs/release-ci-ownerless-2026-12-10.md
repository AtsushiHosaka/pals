# 配備用CIとオーナー操作の削減

2026年12月10日。seq43αで、ブラウザーからの認証情報書き出しと個人のAWS SSOに依存しない配備を検証する。seq43で中止した候補の記録は保全する。seq44では現行の保護済みソースを起点に機能変更を選び、同じコミットでCIと本番受入を確認する。[進捗と判断の記録](https://github.com/AtsushiHosaka/pals/issues/596)

## 他の配備方式からPALSへ適用すること

GitHub Actionsは、配備用の環境に実行元を限定し、同じ環境への配備を1件ずつにできる。AWSの短命資格はOIDCから取得できる。PALSでは既存のMac miniでPRを検証し、その結果がそろった候補だけを別の配備VMへ渡す。[GitHubの配備環境](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/control-deployments) [AWSへのOIDC接続](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)

Herokuは、DB移行などを新しいアプリの起動前に実行し、失敗すると旧版の配備を続ける。Amazon ECSでは新しいタスクの起動とヘルスを監視し、異常時に最後に成功した版へ戻せる。PALSでも署名、通信先の確認、必要な準備は停止前に行う。DBの承認を境に、前任への復帰と、承認済み候補の復旧を切り分ける。[HerokuのRelease Phase](https://devcenter.heroku.com/articles/release-phase) [ECSの配備失敗検知](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-failure-detection.html)

DORAは、小さな差分、継続的なテスト、自動配備の組み合わせを継続的デリバリーの能力として挙げる。PALSでは、ソース差分の回帰をPRで確認し、配備時には同じ候補の署名と本番でしか確認できない切替・受入に時間を使う。[DORAの継続的デリバリー](https://dora.dev/capabilities/continuous-delivery/)

## Mac miniのPR CI

InfraのPR #508では、差分判定から必須チェックの成功まで8分54秒かかった。4つの回帰ジョブすべてが既存のMac miniで通った。最長の切替回帰は8分30秒だった。対象はPRのコミット `39fe85f`。この時間には本番の切替と機能受入を含まない。[ジョブと時刻](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48509789972)

CI専用のPR #507をマージし、Infraの `main` に、GitHub Actions発行の `infra-pr-regression` を必須として設定した。同じリポジトリのPRでは、`docs/` 配下のMarkdownのみの変更に軽量チェックを使い、その他の変更では4つの回帰を実行する。[Infra #507](https://github.com/AtsushiHosaka/pals-infra/pull/507)

12月11日に、Infraの `main` もPR経由に統一した。seq44のAPI統合先と現行Webの配備元でも、PRとGitHub Actionsの必須回帰を管理者に適用する設定を確認した。3ブランチとも必須承認数は0件である。[進捗の記録](https://github.com/AtsushiHosaka/pals/issues/596)

現行の `main` 向けPRでも、APIの実PostgreSQLとTLSを使う回帰が12分05秒、WebのChromiumと本番ビルドを含む回帰が4分02秒で通った。どちらもジョブの開始から終了までの時間で、PRのキュー待ちは含まない。成功したコミットを照合して、CIの変更をマージした。[API #170の実行](https://github.com/AtsushiHosaka/pals-api/actions/runs/48515821780) [Web #124の実行](https://github.com/AtsushiHosaka/pals-webfront/actions/runs/48515822420)

## seq43αの受入条件

署名とDBの切替許可を経て登録・ヘルス確認・後片付けが終わった段階を `deployed_unverified` とする。受入専用ユーザーで本番に1件だけ送信し、実際の回答の完了、保存、表示、再読み込み後の履歴を確認する。同じ実行を再開する際は記録済みのリクエストを追い、新たに送信しない。受入結果は候補の署名済みマニフェストにひも付ける。[受入契約と発行実装](https://github.com/AtsushiHosaka/pals/pull/600)

初回の設定ではPR用の実行環境から配備用を分離し、権限をSTSの本人確認に絞ったロールで資格の取得と更新を実測する。AWSの本番操作権限と専用ユーザーへのDB権限は別に確認する。配備の短縮幅は、開始・通信先の登録解除・再登録・受入・片付けの時刻を、本番で同じ1回の記録から測定する。

## STSの取得と更新

Mac miniのSTS検証専用ランナーで、GitHub OIDCから有効期間7,200秒のAWS資格を取得した。最初のGitHubトークンが失効した後、異なるトークンと異なるSTSセッションでも同じロールだと確認した。ジョブの開始から終了までは5分12秒で、最初のトークンの失効待ちを含む。検証ロールのシミュレーションではSSM操作、IAMポリシー変更、Aurora変更、Cognitoのパスワード変更が明示拒否だった。[実行ログ](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48517849429/job/149052511076) [承認範囲](https://github.com/AtsushiHosaka/pals/issues/602)

初回のSTS検証は、稼働中のPALSとは別のAWSアカウントで実施した。その後、承認を受けて本番のIAMにGitHub OIDCを1件登録し、発行元と対象を読み戻した。本番に設けた本人確認専用ロールでも、Mac miniで有効期間7,200秒の資格の取得と、初回のGitHubトークン失効後の再取得が通った。ジョブの開始から終了までは5分12秒だった。このロールに配備権限は付与していない。[本番の検証ログ](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48524671722/job/149076146304) [登録の承認](https://github.com/AtsushiHosaka/pals/issues/605)

初回の構築ではAWS CLIをランナーのユーザーが実行できず、1回止まった。権限を直した後も、GitHubが実行ごとに異なる認証の配信先を返し、固定したホスト名の検査で2回止まった。署名の検証と用途の照合を保ち、GitHubの配信用ホストを照合するよう改めた。[初期試行](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48516229169) [配信先の診断](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48517464490)

## 配備実行環境と本番の読み取り

Mac miniの配備専用VMで、専用の非管理者ユーザー、ホストのファイル共有なし、承認ファイルの書き込み禁止、固定AWS資格なしをGitHub Actionsで確認した。ジョブの開始から終了までは7秒。最初の試行は登録されていないラベルを要求したため待機し、ラベルを直して再実行した。[成功ログ](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48526774082/job/149083473061)

同じ配備専用VMで、本番AWSの本人確認用ロールの短命資格を取得した。最初のGitHubトークンの失効後にも、別のトークンで同じロールの資格を取得できた。ジョブは失効待ちを含めて310秒だった。配備用ユーザーでChromiumを起動する試験では、初回は作業ディレクトリに入れずに停止した。配備専用の実行場所に移して再試行すると、ローカルの確認ページを読み込めた。[本番STSのジョブ](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48532903484/job/149104644521)

本番の固定SSM文書を版とSHA-256まで指定し、APIと証明ワーカーの2件で稼働情報の取り出しを確認した。読み取り専用のCognito確認関数では、承認した公開クライアントの更新条件を正しく判定し、呼び出し側でクライアント指定を追加すると拒否した。観測と確認関数の試験には既存の管理権限を使用した。配備用の権限での実行と本番トラフィック切替は未検証。

受入専用アカウントの作成手順は、既存アカウントが見つかれば停止する。新しく作ったアカウントは、不変のユーザーIDで無効化し、状態を読み戻す。本番の読み取り試行で、対象の公開クライアントと、予定したアカウントが存在しないことを確認した。この試行ではアカウントを作成していない。[受入専用アカウントの作成前照合](improvement-journal/entries/2026-12-10-acceptance-provision-dry-run.md)

承認後、本番Cognitoに受入専用アカウントを1件作成した。招待メールの送信を抑止し、無効かつ確認済みであることを別のCognitoの読み取りでも照合した。セッションの発行や、アプリ側の課金権限の付与は別の検証とする。[初回作成の承認と結果](https://github.com/AtsushiHosaka/pals/issues/609)

受入専用アカウントに固定した本番の発行関数で、既存の管理資格からセッションを1回発行し、失効させた。終了時にはアカウントを無効状態に戻し、一時セッションファイルを削除した。本番のLambda同時実行上限は10で、発行関数に専用枠を1つ確保する設定はAWSに拒否された。継続運用で並行呼び出しを防ぐ設定と、配備ランナー自身からの呼び出しは未検証。[初回試験の承認と結果](https://github.com/AtsushiHosaka/pals/issues/610)

上限を11にする申請を1回試した。AWSは既定の1,000を超える入力を求め、申請を受理しなかった。発行と失効だけを対象に、1件の期限付きロックで並行実行を防ぐ代替案を用意した。[上限申請の結果](https://github.com/AtsushiHosaka/pals/issues/612)

代替案を本番の発行関数で試した。テスト用ロックを保持した状態では発行が拒否され、解除後の発行と失効は通った。専用アカウントの無効状態、ロックが残っていないこと、同時実行上限10の維持を読み戻した。配備ランナーへ呼び出し権限を付与する前の、既存管理資格による試験。[発行関数の排他制御](https://github.com/AtsushiHosaka/pals/pull/613)

次に、Mac miniの配備専用VMから、受入の発行用と観測用に分けた2つのAWS資格を取得した。有効期間はいずれも900秒。固定関数でCognitoの更新条件と、専用アカウントの無効状態を確認し、ジョブは26秒で完了した。[承認と結果](https://github.com/AtsushiHosaka/pals/issues/615)

APIと証明ワーカーの状態を返す読み取り専用関数を本番に設定した。発行した関数のコード、固定SSM文書の番号・ハッシュ、応答先を照合した。呼び出しから読み取り結果の返却までは、APIが8.77秒、証明ワーカーが8.22秒だった。既存の管理経路からの試験で、配備ランナーからの呼び出しは未検証。[承認と結果](https://github.com/AtsushiHosaka/pals/issues/617)

署名前のホスト確認も固定の読み取りに切り替え、本番に初回の7件を設定した。既存の管理経路から新版を呼び出し、候補のディレクトリがまだ存在しないことをcontrolで8.73秒、computeで8.21秒で確認した。準備用と署名用のロールはIAMシミュレーション29項目が想定どおりだった。実際の署名ワークフローは未実行。[承認と結果](https://github.com/AtsushiHosaka/pals/issues/620)

## ホスト転送の回帰

Mac miniのホスト試験で、配備コントローラーのコードまでホストに転送し、コマンドの62,000文字上限を超えた。次の候補では転送は通ったが、ホストが必要とする復旧と稼働確認のファイルまで外していたため、controlの2試行が失敗した。依存するファイルをすべて転送する検査を加えた後、ローカルのLinux・Dockerで両ホストの4試行が通った。その修正を含む候補 `12bdf4c` でも、Mac miniのホスト試験4件が通り、ジョブは49秒だった。[最初の失敗](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48536518622/job/149117319014) [再試行](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48538000949/job/149122664378) [修正後の成功](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48539335442/job/149127351628)

候補 `12bdf4c` の回帰ジョブ4件と必須チェックはすべて通った。差分判定の開始から必須チェックの完了までは9分43秒で、最長の回帰は9分18秒だった。[CI実行](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48539335442)

ステージング試験の二重実行を20件外した。1件ずつ転送する経路と、一括転送での失敗・再開の検査はそれぞれ実行する。計画テストの一部では、試験用のGitリポジトリを毎回作る処理を、初期状態を個別にコピーする方式に変えた。同じ173件を含む5ファイルをローカルで各3回実行した中央値は53.81秒から32.83秒。Mac miniのCI全体に対する短縮幅は未計測。[試験用Gitの比較](improvement-journal/entries/2026-12-10-infra-git-fixture-seed.md)

次の候補 `00beba4` では、親リポジトリの固定コミットを更新した際に検査側の比較値が古いままで、Mac miniの必須CIが失敗した。取得と照合が同じ固定値を参照するよう修正した。回帰ジョブの失敗までの時間は8分42秒だった。[失敗ログ](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48546066586/job/149150749394)

参照を修正した `9c2f0d1` は、Mac miniで回帰ジョブ4件と必須チェックを通過した。差分判定の開始から必須チェックの完了までは10分3秒で、そのうち計画テストは5分21秒だった。以前の候補とはテスト範囲も異なるため、CI全体が短くなったとはまだ判断できない。[成功ログ](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48548769172)

署名ロールの分離を含む次の候補 `8e8dd8e` では、署名ゲートが新しい署名アダプターをハッシュに含める一方、検査側の比較対象にそのファイルがなく停止した。比較対象を修正した `4ba7bd7` を含む候補 `3486d6a` は、Mac miniで回帰4件と必須チェックが通った。差分判定開始から必須チェック完了まで11分14秒だった。[失敗ログ](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48550707077/job/149166777920) [修正後の実行](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48553184536)

計画工程を並列化した候補 `5b2aa80` は、同じMac miniで319秒から269秒になった。短縮は計画工程の50秒で、本番の所要時間は未計測。後続候補の回帰中にランナーとGitHubの接続が切れ、計画工程は結果未確定。[工程の比較と切断の記録](improvement-journal/entries/2026-12-10-alpha-anchor-and-ci-timing.md)

seq43αが引き継ぐ現行4イメージを本番レジストリで確認し、署名検証済みの前任マニフェストを含む10ファイルを配備専用VMへ配置した。全ファイルのハッシュが一致した。配備制御の `main` にPR経由とCIを必須にする設定を反映した。[前任の照合と配備制御](improvement-journal/entries/2026-12-10-alpha-anchor-and-ci-timing.md)

本番に固定SSM文書29件を追加し、既存分を含む30件の番号とハッシュを照合した。初回にAWSが拒否した12件は、入力の上限を保ったまま書き直した。観測用の固定Lambdaは未登録候補を拒否した。受入専用の無料枠確認はHTTP 403で停止し、一時セッションを失効させた。[本番登録の記録](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7589740791) [修正後のMac mini回帰](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48568305625/job/149229268579)

## 実行IDから署名と最終確認までをつなぐ

準備、候補への署名、2台分のカタログ署名、最終計画の照合を実行ID一つで起動する `release-approved.yml` を、配備管理リポジトリに取り込んだ。各ジョブは管理者が保護した承認ファイルと直前の結果を照合する。今回の最終ジョブは照合までで、切替の起動にはつないでいない。[配備管理 #12](https://github.com/AtsushiHosaka/pals-release-ops/pull/12) [取り込み後の回帰](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48635155495)

取り込み後の `7814433` で、Mac miniの配備用VMの分離確認が7秒で通った。配備用ユーザーに管理者の承認ファイルを書き換える権限がなく、Mac本体のユーザーディレクトリや固定のAWS資格ファイルがないことを確認した。分離確認ではAWS資格を発行していない。[配備用VMの確認](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48635396072)

Infraの `57b10d5` はMac miniの回帰4件と必須チェックを通過した。差分判定の開始から必須チェックの完了まで10分25秒だった。これはCIの所要時間で、本番の切替と機能受入は未実施。[Mac miniの回帰](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48633645436)

準備ロールの初回更新は、AWSの信頼ポリシー上限2,048文字を超えたため拒否された。4つの実行元で共通する条件を一つにまとめた結果、同じ条件が1,263文字に収まった。変更前の設定が維持されていることを本番から読み戻し、修正後は読み取りの計画まで確認した。[修正コミット](https://github.com/AtsushiHosaka/pals-infra/commit/d399976) [AWS IAMの上限](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_iam-quotas.html)

署名前の下書き計画とホスト確認を自動化した。期限切れの観測は取り直し、ホストの拒否や読み取り失敗があれば署名前に止まる。取り込み後の回帰を確認し、本番IAMの既存3ロールに固定ワークフローの参照4件を追加した。役割ごとの新旧の参照をAWSから読み戻した。新しい経路での候補署名と切替は未実施。[配備管理 #13](https://github.com/AtsushiHosaka/pals-release-ops/pull/13) [設定の確認](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7599592569)

オーナー取得と中止に使う固定SSM文書5件を本番に公開し、各文書の番号と本文を照合した。中止専用の3ロールとP-256鍵も、操作権限を付ける前の状態で読み戻した。現行の配備ロールで12通りの対象と操作を権限シミュレーションにかけ、全件が拒否された。文書の起動と、通常配備・復旧を組み合わせた排他試験は未実施。[公開と照合の記録](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7600220144)

カタログの登録を最終計画の確認より前に済ませ、登録したS3オブジェクトの版を固定する処理を追加した。本番の既存発行ロール1件に、版を固定した実行元を1つ追加した。AWSから読み戻し、元の実行元2つと操作権限が維持されていることを確認した。共有台帳1件には `dynamodb:BulkPutItems` の拒否だけを追加し、同じポリシーのほかの条件を維持した。[配備管理 #14](https://github.com/AtsushiHosaka/pals-release-ops/pull/14) [本番での確認](https://github.com/AtsushiHosaka/pals/issues/596#issuecomment-7601146563)

Infraの `8a846791` のMac mini CIは、実行の作成から完了まで9分41秒だった。主検証ジョブの中では、プラン生成と配備の契約を確かめるステップに3分46秒かかった。本番の停止時間はまだ測定していない。[Mac miniのCI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48649579986)

Mac miniの `b11bec44` では、同じ定義をプランの各行で読み直す処理を除き、該当ステップが217秒になった。変更後のCI全体は11分33秒だった。主検証ジョブは実行作成の120秒後に始まり、変更前の17秒より待った。本番の配備時間は、CI実行の所要時間と別に測る。[変更後のMac mini CI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48654102512)

事前発行の修正では、事前計画に最終計画専用の項目がない場合にも、計画のハッシュと両ホストの署名を照合できるようにした。修正版を反映し、本番の発行ロールに設定した固定参照1件をAWSから読み戻した。公開済みの版を再利用する変更も配備管理に取り込んだ。Mac miniでタイマーの配置と発行自体を試す作業が残る。[修正 #15](https://github.com/AtsushiHosaka/pals-release-ops/pull/15) [再利用 #17](https://github.com/AtsushiHosaka/pals-release-ops/pull/17)

任意のシェル実行に依存していたホスト観測に、固定の読み取り専用SSM文書と観測Lambdaの第3版を追加した。AWSの管理用セッションで、第3版から本番のcontrolとcomputeがともに読み取れることを確認した。配備専用ロールからの呼び出しは、関連するCIと権限の照合後に試す。[固定観測の候補CI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48656523049)

本番の準備ロールに第3版の呼び出しと、4つの保管先からのイメージ読み取りを追加した。IAMシミュレーションでは、期待どおり10件が許可され、別の観測版、別の保管先、直接のSSM操作、署名、イメージ書き換えなど10件が拒否された。配備用VMから同じロールを使う試験は未実施。[準備ロールの候補CI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48658791439)

Mac miniの配備用VMを7秒のジョブで診断した。管理者権限や固定AWS資格のない状態を確認した。カタログ用タイマーと、配備ユーザー専用の標準Dockerソケットは利用できなかった。前任の入力10ファイルは配置済みで、別のジョブで組み立てだけを検証している。[VMの診断](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48660175559) [組み立ての試験](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48577705592)

署名前の承認を1つにまとめる処理と、署名後に最初の計画を生成する処理を配備管理へ取り込んだ。組み立て・署名・カタログ署名・最終照合で承認形式を揃える修正を別のPRに出した。呼び出し元の参照は、配備用VMと権限の準備後に切り替える。[承認の共通化](https://github.com/AtsushiHosaka/pals-release-ops/pull/16) [固定参照の修正](https://github.com/AtsushiHosaka/pals-release-ops/pull/19)

承認済みの4イメージを署名前に配備用VMへ取得する処理を実装した。署名後にイメージが消えても、同じ承認と署名を照合し、初回計画から再開する。Infraの `11d0ddfe` はMac miniの必須CIを9分46秒で通過した。配備管理の回帰も通過し、本番の準備・マニフェスト署名・カタログ署名の3ロールに、この版の担当ジョブだけを追加した。適用前後にロールIDと信頼条件をAWSから読み戻した。配備用VMからの実行は初回設定後に確認する。[再開の修正](https://github.com/AtsushiHosaka/pals-release-ops/pull/20) [Infraの回帰](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48664518670)

次のCI短縮では、プログラムを起動する前に照合したGitコミットを記録にも使い、直後の二重読み取りを外した。同じローカルのフリーズ回帰26件で、Gitの呼び出しは6,188回から5,060回に減った。両方で26件が通過した。Mac miniの各1回の比較では計画工程が212秒から202秒、CI全体が586秒から580秒になった。本番配備時間は未計測。[Infraの変更](https://github.com/AtsushiHosaka/pals-infra/commit/522238c8) [変更後のMac mini回帰](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48666340475)

配備の入口では、組み立てと署名の前に、実際のMac mini配備用VMで前提を確認する。以前の組み立て用候補を指定した実機試験では、Python、Docker、Terraform、タイマー、候補の設定の不足を11秒でまとめて報告し、終了コード1で停止した。署名で使うDockerの検査も署名前に呼ぶようにしたが、この試行では候補の設定が揃わず未実行。AWS資格の発行、署名、本番切替は行っていない。[配備の入口](https://github.com/AtsushiHosaka/pals-release-ops/pull/21) [実機の停止記録](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48675054634)

配備用VMはUbuntu 24.04 ARM64。必要なUID・GIDの範囲と委譲設定はあるが、ユーザーの常駐サービスは未起動。署名済みの公式パッケージから、対応するRootlessKitを含むDockerを用意した。Pythonの依存ライブラリ、Terraform、既存タイマーと一括で設定できる。展開と再実行、転送が途中で切れた場合の停止をローカルで確認した。実機への適用には、既存の管理SSH鍵の承認が必要。[実機の構成](https://github.com/AtsushiHosaka/pals-release-ops/actions/runs/48669590281)

切替後に受入する方式では、過去の停止時間から通知窓を見積もって拒否する判定を、署名、切替開始、DB切替許可の3か所から外した。従来の判定で拒否された2つのケースは、修正後の切替テストを通過した。実際の通知期限と、切替前後の復旧処理は確認を続ける。変更はInfraのPRに反映し、本番適用は未実施。[オーナーの決定](https://github.com/AtsushiHosaka/pals/issues/628) [変更と回帰](https://github.com/AtsushiHosaka/pals-infra/pull/509)

計画テストを他のInfra回帰と並行させた。Mac miniでPRの実行作成からマージに必要なチェックの完了まで、分割前は9分39秒、分割後は8分36秒だった。両方のテストの成功を必須にし、対象のテストは維持した。各1回の計測で、キュー待ちを含む。[分割前](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48666340475) [分割後](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48674748693)

## seq44の変更候補

稼働中のAPIを起点に、レビュー済みの接続プール変更だけを3ファイルに取り込んだ。緊急時は `PALS_DB_POOL_ENABLED=false` で従来の接続方式へ戻せる。Mac miniの必須API回帰は候補コミット `bb2c682` で3分11秒、変更前の基準コミット `e521733` で3分17秒。どちらもジョブの開始から終了までの時間で、キュー待ちや本番での配備時間は含まない。[候補PR](https://github.com/AtsushiHosaka/pals-api/pull/171) [候補CI](https://github.com/AtsushiHosaka/pals-api/actions/runs/48526893395) [基準CI](https://github.com/AtsushiHosaka/pals-api/actions/runs/48526566137)

`bb2c682` のARM64イメージを、隔離したPostgreSQL 16にTLS 1.3で接続した。`PALS_ENV=prod` の既定値では、連続した24回の読み取りで2接続を使った。明示的に無効化すると24回で24接続だった。どちらの設定でも、保存した行を読み直せた。途中で中断した書き込みは残らず、試験用DBとネットワークも削除した。本番の負荷やレスポンス時間は未計測。

## 過去の停止を延ばした箇所

前の切替記録では、通知抑制の開始からDBの切替許可まで195秒だった。その直後の観測失敗で手順が止まり、前進修復を始めた後も各操作の前に本番状態を読み直した。接続先の再登録が終わったのは通知抑制の開始から1,709秒後だった。受入リクエストは再登録より後に送っている。今回のセッション自動化は人の待ち時間を減らす。停止時間の短縮は、切替の復旧経路を別に測って判定する。[切替停止の原因記録](https://github.com/AtsushiHosaka/pals/issues/564)

新しい復旧処理でも、段階が成功した時点ではリースが残る。ローカルで、同じ候補の直後の段階が満了直前まで拒否されることを再現した。各リースは最低650秒で、3段階の初段開始から最終段開始までは最低1,300秒かかる。前の段階の実行時間もこの間隔に含む。短縮するには、完了した操作と書き込みの排他を照合し、直後の段階へリースを渡す処理が必要になる。[復旧リースの実装](https://github.com/AtsushiHosaka/pals-infra/blob/aa1588564f9d1fe523be4f03bc1476ea2eba5378/host/private-runtime/release_restore_lease.py#L296)
