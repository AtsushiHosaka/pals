# 受入セッションの自動発行（オーナーの手作業を無くす設計）

発行ツールはローカルで検証済み。実環境での発行状況は「7. 本番での実測」に記録する。現行のリリース方針は、オーナーがログイン済みのブラウザアカウントでの受入を承認している。専用ユーザー方式の運用には方針の変更と、プラン付与や本番での初回発行の承認が要る。[方針の変更案](https://github.com/AtsushiHosaka/pals/pull/591) · [受入ランナー](release-acceptance-runner.md) · [短命トークンの旧案](release-acceptance-credential.md)

## 1. 現状の制約（事実）

| 項目 | 内容 | 根拠 |
|---|---|---|
| 形式 | `{"schema_version":"pals.acceptance-session.v1","origin":"https://palschat.site","session_storage":{…}}`。`session_storage` は `CognitoIdentityServiceProvider.<clientId>.LastAuthUser` と、`.<user>.` の `idToken` `accessToken` `refreshToken` `clockDrift` | `release_run_freeze.check_session`、seq33 の実物 |
| `session` 段 | 自分の通常ファイル、symlink 不可、**mtime が 600 秒以内**、https origin、非空、1 MiB 以下。移動して 0600 で置く。S 用と A 用で 2 回 | `release_run_freeze.py:73-100` |
| gate | refresh token が**ちょうど 1 個**。app client が rotation 無し・secret 無しで、その refresh token で `REFRESH_TOKEN_AUTH` を実際に 1 回通す（証拠は 900 秒以内）。Google ログインの `pals:cognito:oauth_tokens` 経路は refresh token が無く止まる | `release_gate_collect.py:213-246` |
| 受入ブラウザ | 同じファイルで context を seed。claims（iss・sub・client_id・token_use）が一致する access token を使い、context ごとに refresh は 1 回だけ。新しい session は書き戻さない | `release-post-request-browser.cjs` |
| app client | 公開 client（secret 無し）。`ALLOW_USER_PASSWORD_AUTH`、`ALLOW_USER_SRP_AUTH`、`ALLOW_REFRESH_TOKEN_AUTH`。refresh 1 日、access 30 分、id 15 分（実測。Terraform の記述は 1 時間）。MFA 無効 | `pals-infra/terraform/main.tf:128-157` |
| 課金・制限 | API は初回の token から利用者を自動で作る。無料は生涯 3 回、1 時間 10 件。Pro は 1 時間 60 件。token プランは見積り必須 | `billing_postgres.py`、`proof_requests.py:65-66` |

つまり必要なのは「Cognito が正式に発行した、メールとパスワードログイン相当の token 組」だけで、ブラウザやオーナーが必須なのではない。

## 2. 選択肢

| 案 | 内容 | 安全性 | 変更の大きさ | 判定 |
|---|---|---|---|---|
| **A. 一回限りのパスワードで発行** | 専用の非管理者ユーザーに乱数パスワードを設定し、公開クライアントで1回ログインする。直後に別の乱数へ再設定し、終了時は全セッションを失効させる | パスワードはプロセス内だけで使う。発行者には受入用Cognitoプールに限定した権限が要る | 発行ツールと手順を追加。承認済みのAWSプロファイルを使う | 推奨 |
| B. 長期の受入用資格を Secrets Manager に保管 | オーナーが 1 回だけパスワード等を用意 | 常設の秘密が増える。保管・ローテーション・参照権限の設計が要る。漏れた場合に本番ログインが可能 | Secrets Manager、IAM、運用が増える | 不採用 |
| C. `AdminInitiateAuth`（ADMIN_USER_PASSWORD_AUTH） | パスワードを SRP でなく管理者 API で渡す | A と同等。ただし app client に `ALLOW_ADMIN_USER_PASSWORD_AUTH` を足す Terraform 適用が要り、gate が実測する client 構成も変わる | 本番 Cognito client の変更が必要 | A で足りるため不採用 |
| D. 旧案（短命の access token のみ、refresh なし） | `release-acceptance-credential.md` の方式 | refresh token が無いので gate の `session_file`（refresh proof）を通れず、gate・受入ブラウザの契約と合わない | gate 側の改修が要る | 不採用 |
| E. カスタム認証（Lambda trigger） | 署名付き assertion で token を出す | 本番 Cognito と Lambda の新設。攻撃面が増える | 大 | 不採用 |

方式Aを推奨する。公開クライアントで発行するrefresh tokenが1個で、ローテーションを伴わない場合、既存の受入ゲート、ブラウザ、`session`段の入力形式を使える。

## 3. 方式 A の設計

発行スクリプト: [`pals-scripts/release-acceptance-session-issue.py`](../pals-scripts/release-acceptance-session-issue.py)。出力は固定コードの 1 行 JSON だけで、token・パスワード・claims の値は出さない。

- `check`はSTSのアカウントを照合し、期待するARNを指定した場合はARNも照合する。公開クライアントが非ローテーション方式の`ALLOW_REFRESH_TOKEN_AUTH`と`ALLOW_USER_PASSWORD_AUTH`を許すこと、専用ユーザーのメールと状態が条件を満たすことを読み取る。
- `issue --out <絶対パス>`: 上記の検査後、ユーザーを enable、乱数（48 文字）を恒久パスワードに設定、公開 client で 1 回ログイン、**ログインの成否にかかわらず**別の乱数へ再設定（失敗したら fail-closed でファイルを書かない）、token の claims（iss・aud・client_id・sub・グループ無し・残り 5 分以上（本番の id token は 15 分、access token は 30 分、refresh は 1 日。gate と受入は refresh に頼る））を確かめてから、0700 の自分のディレクトリへ 0600 で作成（既存ファイルは拒否）。
- `revoke`: global sign-out、乱数への再設定、DISABLE。途中で 1 つ失敗しても残りを続け、失敗があれば `revoke_incomplete`。
- `provision`: 受入ユーザーの 1 回限りの作成（`MessageAction=SUPPRESS`、`email_verified=true`、乱数パスワード、作成直後に DISABLE）。既定は dry run、`--apply` で実行。

安全性の要点:

- パスワードは argv・環境変数・ファイル・ログに載せない（プロセス内の乱数のみ）。チャット・Git・SSM にも出ない。
- 公開クライアントへの`InitiateAuth`は署名なしで呼ぶ。AWSの実行ロールはユーザー状態の確認と管理操作に使う。
- 受入ユーザーは管理者グループに属さない（`issue` が拒否）。通常のアカウントとして動くので、管理権限・課金管理・他人のデータへの権限は持たない。
- 常設の秘密が無い。ユーザーは普段 DISABLED で、ログインの窓（発行〜リリース終了）だけ有効。refresh は 1 日で切れ、`revoke` で明示的に失効する。
- メールは Cognito から送らない（SUPPRESS）。復旧メールの宛先は、オーナーが管理するドメインの、メールボックスが無いアドレスにする（案: `release-acceptance@palschat.site`）。
- 本番の gate 要件（rotation 無し・secret 無し）は `issue` が毎回実測して満たさなければ拒否する。

残る限界（正直に）:

- 「1 時間 1 件」と「支出上限」のサーバー側強制は、この方式では**追加していない**。既存の制限（無料 1 時間 10 件・Pro 60 件、プランの quota、token プランは `max_utilization_tokens` による 1 件ごとの上限）と、ユーザーが普段 DISABLED であることで代替する。受入ユーザー専用の上限が要る場合は、API 側の別の変更として提案する（本 PR の範囲外）。
- パスワード再設定後のrefreshは未検証。初回リハーサルではS発行直後のrefreshを確認し、A発行後にSとAの両方を再確認する。発行直後のrefreshが拒否される場合は方式を見直す。A発行後にSだけが失効する場合は、2人目の専用ユーザーとプラン付与を別途承認したうえで再検証する。
- `issue`がユーザーを有効にした後、ログイン・再設定・ファイル書き込みの途中で失敗すると、Cognito側の状態が変わっていることがある。AWSの応答が不明な場合も同様。失敗した段階とユーザー状態を確認し、進行中のA/Sや復旧にそのユーザーのセッションが不要と確認してから`revoke`する。

### 発行に使うAWSプロファイル

既定は`pals-prod-member`。この方式ではAWS SSOの期限切れ時に再ログインが必要になる。承認済みの処理環境で非対話のAWSプロファイルを使う場合は、全コマンドで`--aws-profile <プロファイル名>`と`--expected-caller-arn <STSのassumed-role ARN>`を指定する。ロールセッション名まで含む完全一致を使う。STSが返すアカウントとARNを照合してからCognitoを呼ぶ。資格情報はAWS SDKで取得する。

定常運用の権限は、対象のCognitoプールに必要な読み取りと`issue`・`revoke`の操作に絞る。実際のプロファイル発行、IAMの付与、実環境での有効期限確認は別途行う。リリースゲートには発行者とは別のSSO検査がある。発行プロファイルを変えても、その検査とオーナーの切替承認は残る。

## 4. オーナーの承認が要る項目

1. **policy・AGENTS.md の文言変更**（別 PR「policy 変更案」）。方式の変更そのもの。
2. **受入ユーザーの作成**（本番 Cognito への書き込み）。メールアドレスの決定（案: `release-acceptance@palschat.site`）。
3. 専用ユーザーへの恒久token Pro付与と取消条件を承認する。凍結シナリオの`max_utilization_tokens`は承認済みの上限を使う。付与に使う一時的なDB運用者資格と、付与を実施する担当・時間帯も決める。
4. 受入プールに限った`DescribeUserPoolClient`、`AdminGetUser`、`AdminListGroupsForUser`、`AdminEnableUser`、`AdminDisableUser`、`AdminSetUserPassword`、`AdminUserGlobalSignOut`の権限を確かめる。`AdminCreateUser`は初回の作成担当だけが使う。`check`で実証できるのは読み取った項目までで、書き込み権限は承認済みリハーサルで確認する。
5. seq44の前に`check`、テスト発行、S/A両方のrefresh、受入ブラウザでの本人確認、`revoke`後の無効化とrefresh拒否を確認する。DB付与の読み戻しと見積りの確認は、証明リクエストの送信と区別する。

seq43 の進行中のリリースには触れない。seq43 の手作業の書き出しは従来どおり。

## 5. seq44 の手順書（承認後）

上の承認と実環境での確認を終えてから進める。セッションの出力先には権限0700の専用ディレクトリを使う。プール、クライアント、専用ユーザーと発行プロファイルは承認済みの値を指定する。

### 初回のプラン付与

リリースオーナーを保持していない時間帯に、承認済みのDB運用手順で実施する。`pals_billing_test_admin`のメンバーで、`pals_api_runtime`と`pals_api_billing_runtime`の両方から独立したDBログインを使う。接続情報は承認済みの管理経路から`PALS_BILLING_OPERATOR_DATABASE_URL`に渡す。[token Proの運用CLI](https://github.com/AtsushiHosaka/pals-api/blob/fe339f1/app/release/billing_permanent_pro.py#L32-L62)

1. 承認された専用Cognitoユーザーのsubjectを照合し、付与の間だけ有効にする。付与CLIは有効なsubjectをCognitoで確認する。
2. `python -m app.release.billing_permanent_pro grant --permanent`を承認済みのsubject、固定のgrant ID、理由とともに実行する。`billing_test_entitlement grant`が作る期限付き`complimentary_grant`は、今回の見積りに必要なtokenプランの条件を満たさない。[見積りの対象](https://github.com/AtsushiHosaka/pals-api/blob/fe339f1/app/infrastructure/repositories/token_accounting.py#L132-L149)
3. 同CLIの`list`で同じgrant IDが有効であることを確認する。応答が失われた場合は、元のgrant IDで状態を確認してから再試行を判断する。付与と読み戻しを終えたら、ユーザーを無効にして状態を読み戻す。途中で失敗した場合も無効化を確認し、プラン付与が残っていれば承認済みの取消手順に従う。
4. テスト発行で既存の認証と見積りを確認した後、Cognito側の`revoke`を実行し、ユーザーの無効化を読み戻す。発行した確認用セッションを片付ける。定常の発行は既存のtoken Pro付与を使うので、付与が有効な間はリリースごとのDBログインを要しない。

### 配備当日

以下の`$D`は権限0700の出力先。所要時間は計画値。

| 時点 | 操作 | 所要 |
|---|---|---|
| 事前（数日前） | `release-acceptance-session-issue.py check …`（読み取りのみ。権限・client 構成・ユーザー状態） | 約 10 秒 |
| S の `session` 段の直前 | `… issue … --out $D/S.json` → 直後に `release-run session --run $S --source $D/S.json --apply` | 発行 約 10 秒（AWS 呼び出し 8 回）。10 分の窓には余裕 |
| A の `session` 段の直前（S の gate 後） | `… issue … --out $D/A.json` → `release-run session --run $A --source $D/A.json --apply` | 約 10 秒 |
| サイクル終了後（受入の成否にかかわらず、cleanup と owner 解放の後） | `… revoke …` | 約 5 秒 |

専用ユーザー方式の確認が終われば、受入セッションをChromeから書き出す作業を省ける。AWS SSOの再ログインや切替承認が必要な場合は、発行作業と別に扱う。

注意:

- A/Sには同じユーザーのセッションがある。Cognito側の`revoke`は全セッションに及ぶため、切替と復旧の終了後に実行する。ユーザーの無効化とrefreshの拒否を読み戻し、残ったセッションファイルを片付ける。再実行には新しい`issue`が要る。
- 書き出し直後に、従来の確認 1 行（キー名の個数 1 / 1 / 1）は不要。`issue` が出力する `refresh_tokens: 1` と claims の検査で代替する。
- 失敗コードは `check`・`issue` の `code` に固定語で出る。パスワードと token は出ない。

## 6. 検証の境界

`python3 pals-scripts/tests/test_release_acceptance_session_issue.py` は、偽の SDK で拒否条件・秘密の非出力・パスワードの再設定・出力先の検査・`revoke`・`provision` を確かめ、生成したファイルを gate の鍵規則と受入ブラウザの `refreshDescriptor`（Node）に通す。これは実 Cognito・実 SSO・実ブラウザのリリース受入の証拠ではない。

## 7. 本番での実測（2026-12-09 夜）

- 本番プールのパスワード規則は 14 文字以上・大文字・小文字・数字・**記号**必須（Terraform の記述と異なる）。初回の `provision` は記号の無い乱数が拒否されて失敗した。乱数に記号を加え、作成途中のユーザー（FORCE_CHANGE_PASSWORD）を `provision` が完了できるようにした。
- 本番の token の寿命は id 15 分・access 30 分・refresh 1 日。残り寿命の検査は 5 分以上にした。
- 受入ユーザーは作成済み（CONFIRMED、DISABLED）。本番で見積りを行うにはtokenプランの付与が要る。seq43の凍結シナリオは`max_utilization_tokens`を必須とする。付与の入口と順序は「初回のプラン付与」に記載した。

### seq43 の結果と seq44 の前提

- seq43 は、プラン付与に必要な本番 DB の運用接続が無く、リリース中に台帳外の SSM を本番へ送ると owner 解放を止めるため、**従来の手作業の書き出し**で進める（司令塔の判断）。受入ユーザー（DISABLED）は残す。
- **`check` と `issue` は実行していない。** 実 Cognito での発行（USER_PASSWORD_AUTH のログイン、再設定、`AdminSetUserPassword` が既存 refresh を失効させるか、gate の refresh proof、受入ブラウザの seed）は**未検証（NOT VERIFIED）**。テストは偽 SDK のみ。
- seq44の前に、DBの恒久token Pro付与と、実環境での発行・認証・見積り・失効の確認を終える。定常のリリースでは、対象候補のセッションを発行し、すべての切替・復旧が終わってから失効させる。
