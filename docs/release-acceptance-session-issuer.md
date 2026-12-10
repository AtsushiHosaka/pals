# 受入セッションの自動発行（オーナーの手作業を無くす設計）

状態: 設計と実装（ローカルのテストのみ）。本番の Cognito ユーザー作成・パスワード設定・トークン発行は、オーナーの個別承認が出るまで実行しない。現行の policy と AGENTS.md は「所有者がログイン済みのブラウザアカウント」だけを承認しているため、本書の方式の適用には文言変更の承認が要る（別 PR: policy 変更案）。参照: pals#318、[release-acceptance-runner.md](release-acceptance-runner.md)、[release-acceptance-credential.md](release-acceptance-credential.md)（旧案: 短命トークン）。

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
| **A. 一回限りのパスワードで発行（推奨）** | 受入専用の非管理者ユーザー 1 名。リリース実行者（SSO 管理者権限）が `AdminSetUserPassword` で乱数パスワードを設定し、公開 client の `USER_PASSWORD_AUTH` で 1 回ログイン、直後に別の乱数へ再設定して捨てる。ユーザーは普段 DISABLED。リリース後に global sign-out | パスワードは保存・表示しない。常設の秘密が存在しない。refresh は 1 日で、リリース後に失効。管理者権限は既に実行者が持つものの範囲内 | **web・API・Cognito client・release tooling・Terraform は変更なし**。新規は発行スクリプトと文書のみ | **採用** |
| B. 長期の受入用資格を Secrets Manager に保管 | オーナーが 1 回だけパスワード等を用意 | 常設の秘密が増える。保管・ローテーション・参照権限の設計が要る。漏れた場合に本番ログインが可能 | Secrets Manager、IAM、運用が増える | 不採用 |
| C. `AdminInitiateAuth`（ADMIN_USER_PASSWORD_AUTH） | パスワードを SRP でなく管理者 API で渡す | A と同等。ただし app client に `ALLOW_ADMIN_USER_PASSWORD_AUTH` を足す Terraform 適用が要り、gate が実測する client 構成も変わる | 本番 Cognito client の変更が必要 | A で足りるため不採用 |
| D. 旧案（短命の access token のみ、refresh なし） | `release-acceptance-credential.md` の方式 | refresh token が無いので gate の `session_file`（refresh proof）を通れず、gate・受入ブラウザの契約と合わない | gate 側の改修が要る | 不採用 |
| E. カスタム認証（Lambda trigger） | 署名付き assertion で token を出す | 本番 Cognito と Lambda の新設。攻撃面が増える | 大 | 不採用 |

A を選ぶ理由: 既存の gate・受入ブラウザ・`session` 段が要求する形（refresh token 1 個、rotation 無し、公開 client、Cognito 正規の token）をそのまま満たし、本番の構成変更が要らない。

## 3. 方式 A の設計

発行スクリプト: [`pals-scripts/release-acceptance-session-issue.py`](../pals-scripts/release-acceptance-session-issue.py)。出力は固定コードの 1 行 JSON だけで、token・パスワード・claims の値は出さない。

- `check`: 読み取りのみ。STS の account 一致、app client の policy（secret 無し・rotation 無し・`ALLOW_USER_PASSWORD_AUTH`・`ALLOW_REFRESH_TOKEN_AUTH`）、ユーザー状態（CONFIRMED・MFA 無し・グループ無し・メール一致）を確かめる。
- `issue --out <絶対パス>`: 上記の検査後、ユーザーを enable、乱数（48 文字）を恒久パスワードに設定、公開 client で 1 回ログイン、**ログインの成否にかかわらず**別の乱数へ再設定（失敗したら fail-closed でファイルを書かない）、token の claims（iss・aud・client_id・sub・グループ無し・残り 5 分以上（本番の id token は 15 分、access token は 30 分、refresh は 1 日。gate と受入は refresh に頼る））を確かめてから、0700 の自分のディレクトリへ 0600 で作成（既存ファイルは拒否）。
- `revoke`: global sign-out、乱数への再設定、DISABLE。途中で 1 つ失敗しても残りを続け、失敗があれば `revoke_incomplete`。
- `provision`: 受入ユーザーの 1 回限りの作成（`MessageAction=SUPPRESS`、`email_verified=true`、乱数パスワード、作成直後に DISABLE）。既定は dry run、`--apply` で実行。

安全性の要点:

- パスワードは argv・環境変数・ファイル・ログに載せない（プロセス内の乱数のみ）。チャット・Git・SSM にも出ない。
- `InitiateAuth` は署名なし（UNSIGNED）で呼ぶ。SSO ロールの権限で token を取らない。
- 受入ユーザーは管理者グループに属さない（`issue` が拒否）。通常のアカウントとして動くので、管理権限・課金管理・他人のデータへの権限は持たない。
- 常設の秘密が無い。ユーザーは普段 DISABLED で、ログインの窓（発行〜リリース終了）だけ有効。refresh は 1 日で切れ、`revoke` で明示的に失効する。
- メールは Cognito から送らない（SUPPRESS）。復旧メールの宛先は、オーナーが管理するドメインの、メールボックスが無いアドレスにする（案: `release-acceptance@palschat.site`）。
- 本番の gate 要件（rotation 無し・secret 無し）は `issue` が毎回実測して満たさなければ拒否する。

残る限界（正直に）:

- 「1 時間 1 件」と「支出上限」のサーバー側強制は、この方式では**追加していない**。既存の制限（無料 1 時間 10 件・Pro 60 件、プランの quota、token プランは `max_utilization_tokens` による 1 件ごとの上限）と、ユーザーが普段 DISABLED であることで代替する。受入ユーザー専用の上限が要る場合は、API 側の別の変更として提案する（本 PR の範囲外）。
- `AdminSetUserPassword` が既存の refresh token を失効させるかは**未確認**（NOT VERIFIED）。失効する場合、S 用の後に A 用を発行すると S 用が死ぬ。その場合は S 用と A 用を別ユーザー（`--username` を変えるだけ）にする。初回の本番リハーサルで確認する。
- 実 Cognito・実 SSO 権限での動作は未検証。ローカルのテストは偽の SDK で、契約の形（gate・受入ブラウザが読むキー）だけを実際のコードで確かめた。

## 4. オーナーの承認が要る項目

1. **policy・AGENTS.md の文言変更**（別 PR「policy 変更案」）。方式の変更そのもの。
2. **受入ユーザーの作成**（本番 Cognito への書き込み）。メールアドレスの決定（案: `release-acceptance@palschat.site`）。
3. **受入ユーザーへのプラン付与**（本番 DB への書き込み）。無料のままだと生涯 3 回で尽きる。推奨は、オーナーのアカウントと同種の complimentary プラン。token プランなら、シナリオの `max_utilization_tokens`（1〜1,500,000）をオーナーが決める。
4. **権限の確認**: `pals-prod-member` の SSO 権限セットが、受入プールに対する `cognito-idp:DescribeUserPoolClient` `AdminGetUser` `AdminListGroupsForUser` `AdminEnableUser` `AdminDisableUser` `AdminSetUserPassword` `AdminUserGlobalSignOut`（作成時のみ `AdminCreateUser`）を許すこと。許さなければ、権限追加の承認が要る。リポジトリ内の IaC に SSO 権限セットは無く、実機で `check` を通すまで未確認。
5. **本番リハーサル 1 回**（作成後、seq44 の前）: `check` → `issue` → 受入ブラウザの seed で `GET /v1/auth/me` 相当を確認 → `revoke`。1 回目に上記の「再設定で refresh が失効するか」も確かめる。

seq43 の進行中のリリースには触れない。seq43 の手作業の書き出しは従来どおり。

## 5. seq44 の手順書（承認後）

前提: 上の 1〜5 が完了。`$D=~/pals-release-archive/<seq>/session-src`（0700）。環境値: `ACCOUNT`、`POOL`、`CLIENT`、`USER`（受入ユーザーのメール）。AWS SSO は他の手順と同じ（ログイン済み）。

| 時点 | 操作 | 所要 |
|---|---|---|
| 事前（数日前） | `release-acceptance-session-issue.py check …`（読み取りのみ。権限・client 構成・ユーザー状態） | 約 10 秒 |
| S の `session` 段の直前 | `… issue … --out $D/S.json` → 直後に `release-run session --run $S --source $D/S.json --apply` | 発行 約 10 秒（AWS 呼び出し 8 回）。10 分の窓には余裕 |
| A の `session` 段の直前（S の gate 後） | `… issue … --out $D/A.json` → `release-run session --run $A --source $D/A.json --apply` | 約 10 秒 |
| サイクル終了後（受入の成否にかかわらず、cleanup と owner 解放の後） | `… revoke …` | 約 5 秒 |

オーナーの操作: なし（従来の「Chrome で書き出して 2 回貼る」約 8 分は不要）。ただし AWS SSO のログイン承認は従来どおり。

注意:

- `revoke` は**全サイクルの終了後**にだけ行う。S が引き継ぐ可能性があるため、A の成功が確定するまで S 用のセッションを失効させない。
- 再実行が要るときは、再度 `issue`（ユーザーを enable し直す）。`revoke` 済みの refresh token は使えない。
- 書き出し直後に、従来の確認 1 行（キー名の個数 1 / 1 / 1）は不要。`issue` が出力する `refresh_tokens: 1` と claims の検査で代替する。
- 失敗コードは `check`・`issue` の `code` に固定語で出る。パスワードと token は出ない。

## 6. 検証の境界

`python3 pals-scripts/tests/test_release_acceptance_session_issue.py` は、偽の SDK で拒否条件・秘密の非出力・パスワードの再設定・出力先の検査・`revoke`・`provision` を確かめ、生成したファイルを gate の鍵規則と受入ブラウザの `refreshDescriptor`（Node）に通す。これは実 Cognito・実 SSO・実ブラウザのリリース受入の証拠ではない。

## 7. 本番での実測（2026-12-09 夜）

- 本番プールのパスワード規則は 14 文字以上・大文字・小文字・数字・**記号**必須（Terraform の記述と異なる）。初回の `provision` は記号の無い乱数が拒否されて失敗した。乱数に記号を加え、作成途中のユーザー（FORCE_CHANGE_PASSWORD）を `provision` が完了できるようにした。
- 本番の token の寿命は id 15 分・access 30 分・refresh 1 日。残り寿命の検査は 5 分以上にした。
- 受入ユーザーは作成済み（CONFIRMED、DISABLED）。ただし**受入リクエストの見積り（`/v1/billing/token-quotes`）は token プランが必須**（`token_plan_required` 409）で、seq43 の凍結シナリオは `max_utilization_tokens` を必須とする。受入ユーザーには、プラン付与（`app.release.billing_test_entitlement grant`、運用者の DB 接続 `PALS_BILLING_OPERATOR_DATABASE_URL` が要る）が必要。

### seq43 の結果と seq44 の前提

- seq43 は、プラン付与に必要な本番 DB の運用接続が無く、リリース中に台帳外の SSM を本番へ送ると owner 解放を止めるため、**従来の手作業の書き出し**で進める（司令塔の判断）。受入ユーザー（DISABLED）は残す。
- **`check` と `issue` は実行していない。** 実 Cognito での発行（USER_PASSWORD_AUTH のログイン、再設定、`AdminSetUserPassword` が既存 refresh を失効させるか、gate の refresh proof、受入ブラウザの seed）は**未検証（NOT VERIFIED）**。テストは偽 SDK のみ。
- **seq44 の前提**: リリース owner を持たない時間帯に、承認済みの運用手順で、(1) 受入ユーザーへプラン付与（`billing_test_entitlement grant` と運用者用 DB 接続）、(2) `check`、(3) 確認用の `issue`（別の場所へ出し、1/1/1 と gate の規則を確認して削除）、(4) `revoke` までを済ませておく。リリース当日は `issue` と `revoke` だけにする。
