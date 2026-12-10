# 配備用CIとオーナー操作の削減

2026年12月10日。seq43αで、ブラウザーからの認証情報書き出しと個人のAWS SSOに依存しない配備を検証する。seq43で中止した候補の記録は保全する。seq44では現行の保護済みソースを起点に機能変更を選び、同じコミットでCIと本番受入を確認する。[進捗と判断の記録](https://github.com/AtsushiHosaka/pals/issues/596)

## Mac miniのPR CI

InfraのPR #508では、差分判定から必須チェックの成功まで8分54秒かかった。4つの回帰ジョブすべてが既存のMac miniで通った。最長の切替回帰は8分30秒だった。対象はPRのコミット `39fe85f`。この時間には本番の切替と機能受入を含まない。[ジョブと時刻](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48509789972)

CI専用のPR #507をマージし、Infraの `main` に、GitHub Actions発行の `infra-pr-regression` を必須として設定した。同じリポジトリのPRでは、`docs/` 配下のMarkdownのみの変更に軽量チェックを使い、その他の変更では4つの回帰を実行する。[Infra #507](https://github.com/AtsushiHosaka/pals-infra/pull/507)

現行の `main` 向けPRでも、APIの実PostgreSQLとTLSを使う回帰が12分05秒、WebのChromiumと本番ビルドを含む回帰が4分02秒で通った。どちらもジョブの開始から終了までの時間で、PRのキュー待ちは含まない。成功したコミットを照合して、CIの変更をマージした。[API #170の実行](https://github.com/AtsushiHosaka/pals-api/actions/runs/48515821780) [Web #124の実行](https://github.com/AtsushiHosaka/pals-webfront/actions/runs/48515822420)

## seq43αの受入条件

署名とDBの切替許可を経て登録・ヘルス確認・後片付けが終わった段階を `deployed_unverified` とする。受入専用ユーザーで本番に1件だけ送信し、実際の回答の完了、保存、表示、再読み込み後の履歴を確認する。同じ実行を再開する際は記録済みのリクエストを追い、新たに送信しない。受入結果は候補の署名済みマニフェストにひも付ける。[受入契約と発行実装](https://github.com/AtsushiHosaka/pals/pull/600)

初回の設定ではPR用の実行環境から配備用を分離し、権限をSTSの本人確認に絞ったロールで資格の取得と更新を実測する。AWSの本番操作権限と専用ユーザーへのDB権限は別に確認する。配備の短縮幅は、開始・通信先の登録解除・再登録・受入・片付けの時刻を、本番で同じ1回の記録から測定する。
