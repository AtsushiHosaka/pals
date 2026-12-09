# Aurora から RDS PostgreSQL への移行: 手順と rehearsal（pals#586）

設計と依存箇所は [#586 のコメント](https://github.com/AtsushiHosaka/pals/issues/586#issuecomment-7537024653)、背景は #573 案4。この文書は、実装が済んだあとに使う手順書と、実スナップショットでの rehearsal の準備をまとめる。

**状態**: 手順の骨格。署名 profile（`restore-rds`、`update-rds`）と移行 operator は未実装で、その step 名・command は実装時に確定する（`TBD` と書いた箇所）。ここに書いた時間と費用は、実測がない箇所を「推定」と明記している。本番・AWS には何も実行していない。

## 前提（移行の入口条件）

- 移行先 instance が Terraform（`rds_postgres_enabled = true`）で作成済みで、`rds-ca-rsa2048-g1`・`rds.force_ssl=1`・暗号化・削除保護・PITR 7日を AWS 側の読み取りで確認済み。
- 署名 profile `restore-rds` を含む候補が、通常の gate（release-source-checks、rehearsal、署名前 gate）を通っている。
- 通知 window の長さが決まっている（下の「window の見積もり」）。
- 移行先 DB `pals` は空で、`pals_*` ロールが存在しない（`observe_empty_target` が要求する）。ロールは移行 operator が作る。
- 作業は seq の実機担当が1チャットで行う。他のチャットは本番を読まない。

## 移行 cycle（quiesce 中の流れ）

通常の release cycle（preflight → quiesce → apply → activate → admission 確認 → ingress 復旧）の `apply` の中で、移行 operator が次を行う。順序は設計案で、各段の command は `TBD`。

1. source（Aurora）の確認: 前 manifest の `target` と一致し、application client がいないことを確認。Aurora への書き込みは、この時点から行わない。
2. 移行先（RDS）の確認: 署名 manifest の `target`（instance 識別子・ARN・`db-…` の resource id・endpoint・VPC）と実 AWS の観測が一致し、DB が空であること。
3. source のロール構造を `pg_dumpall --roles-only --no-role-passwords` 相当で取得し、管理ロール（`rds_*`、`rdsadmin`）を除いて RDS に作る。5つの login ロールのパスワードは、Aurora と同じ値を operator の入力から設定する（新しい secret を作らない）。
4. source を `pg_dump`（スキーマと data）し、RDS へ `pg_restore --no-owner --no-acl`。owner と ACL は、型付き plan で再生する（`cloud_restore_ownership` の部品を流用）。
5. 検証（1つでも不一致なら失敗）:
   - 構造 digest（owner・ACL・routine・default ACL・column ACL・sequence・DB ACL・ロケール）が source と一致。
   - 全表の行 hash が source と一致。
   - ロール属性とメンバーシップが source と一致。
   - 最新の admission 行が前 manifest の行と完全一致（`apply_update` が要求する）。
   - `vector` と `pgcrypto` が `public` にある。PG のメジャーが 16。TLSv1.3 で接続できる。
6. 新 manifest（target が RDS）の admission を、RDS 上で `admit_in_transaction` により書く。ここが point of no return。
7. 以後は通常の activate（api・reconciler を新 env で起動）、health、ingress 復旧、受入。

### 失敗時

| 失敗した位置 | 状態 | 復旧 |
|---|---|---|
| 1〜5（admission 前） | Aurora は書かれていない。RDS は未 admit。 | 既存の「admission 前の復旧」で旧 manifest（Aurora）の actor を戻す。RDS は空へ戻す（drop と再作成。次回の再実行は同じ手順から）。 |
| 6 の直後〜受入前 | RDS が admit 済み。Aurora の内容は quiesce 時点で止まっている。 | 前進修復（RDS 上）。Aurora へ戻す場合は、この間に RDS へ書かれた分が失われるため、利用者の書き込みが無かったと確認できるときだけ（`TBD`: 条件と手順を rehearsal で確定）。 |
| 受入後 | RDS が正本。 | Aurora は書かれていない古い複製。戻すなら新しい移行（RDS→Aurora）として扱う。 |

### Aurora の扱い

- 移行 cycle では Aurora を削除しない。停止もしない（rollback 先として残す）。
- 削除の条件: 移行した release が `accepted` になり、RDS で7日以上問題がなく、手動スナップショットから RDS への復元を一度確認している。削除の前に、手動スナップショットを取り、削除保護を外し、最終スナップショットを付ける。猶予7日の二重費用は約 $26（推定、#573）。

### window の見積もり（推定、未測定）

- 通常 cycle の traffic 除去区間は、実測で最大 793 秒（#509）。
- 80MB の dump・restore・検証の追加は、dump 約10秒、restore 約30〜60秒、ownership 再生と digest 比較 約60〜120秒、ロール作成 約10秒の見込み。合計で 約2〜4分。
- したがって約 950〜1,100 秒で、上限 1,200 秒に近い。復旧予算も同じ window に含まれる。rehearsal で実測し、収まらなければ個別の上限をオーナーが判断する。

## rehearsal: 本番の状態から一時 cluster を復元する

**この手順は、オーナーの指示があるまで実行しない。** 目的は、移行 operator を実装したあとに、本番相当のデータで次を実測すること。

- dump・restore・検証の所要時間（上の window の見積もりの根拠）。
- 構造 digest・行 hash・ロール属性が一致するか。
- `proof_flow_index` の provenance（endpoint・resource id・pgvector 版・server_version）がどう変わるか。
- 移行先で API が起動し、readiness が通るか。
- 一時 RDS の TLS（TLSv1.3、既存 CA bundle で `verify-full`）。

### 準備（読み取り・費用なし）

1. 復元元を決める。**既存の自動バックアップからの時点復元（PITR）を使う**。本番 cluster への書き込みも、手動スナップショットの作成も要らない。最新の復元可能時刻を `describe-db-clusters`（`LatestRestorableTime`）で確認する。
2. 一時リソースの名前は `pals-rehearse-<12hex>`（既存の `aurora-compatibility` と同じ流儀）。タグに `Purpose=rds-migration-rehearsal`、`AdmissionEligible=false` を付ける。
3. 既存の VPC・DB subnet group・control SG を使う。SG は、一時 cluster・一時 instance 用に、control からの TCP 5432 のみを許す専用 group を作る（`terraform/aurora-compatibility` の SG と standalone ルールの流儀）。

### 実行（本番アカウントへの書き込みを伴う。指示後のみ）

1. 一時 Aurora cluster を PITR で復元する（`restore-db-cluster-to-point-in-time`、serverless v2 の 0.5〜1 ACU、暗号化、削除保護なし、バックアップ保持1日）と、writer instance 1台。
2. 一時 RDS instance を Terraform の `rds_postgres_enabled` と同じ設定（db.t4g.small、gp3 20GB、`rds-ca-rsa2048-g1`、`rds.force_ssl=1`）で、**別の識別子**・削除保護なしで作る。本番の `pals-prod-rds` は作らない。
3. 実 control host の外では実行しない（SG と TLS bundle の都合）。ただし本番 actor には触れない: 一時 DB への接続だけを行う one-shot の container から、`TBD`（移行 operator の rehearsal 用入口）を実行する。pg client は image にまだ無いため、実装時の判断（#586 の要判断4）に従う。
4. 測定項目を記録する: 一時 cluster の復元時間、dump・restore・ownership 再生・digest 比較・ロール作成のそれぞれの秒数、`pg_stat_ssl` の version、`SELECT extversion FROM pg_extension WHERE extname='vector'`（Aurora と RDS）、構造 digest と行 hash の一致、`proof_flow_index` の新 provenance。
5. 失敗した場合も、結果を記録してから次の「片付け」を行う。

### 片付け（必須。完了を確認してから報告する）

1. 一時 RDS instance を削除する（`--skip-final-snapshot`、`--delete-automated-backups`）。
2. 一時 Aurora の writer instance、続けて cluster を削除する（`--skip-final-snapshot`、`--delete-automated-backups`）。instance だけの削除では cluster の volume の課金が残る。
3. 一時 SG と standalone ルール、RDS 管理の master secret（削除後に残っていないこと）、手動スナップショット（作った場合）、CloudWatch Logs の log group を削除する。
4. 独立に確認する: `describe-db-clusters`・`describe-db-instances`・`describe-db-snapshots`・SG のルールに、`pals-rehearse-` で始まる名前が残っていないこと。
5. 費用: 翌日に Cost Explorer で実額を確認し、見積もりとの差を #586 に書く。

### 費用の見積もり（推定。東京の価格は過去30日の実績からの逆算と #573 の価格表）

| 項目 | 前提 | 費用 |
|---|---|---|
| 一時 Aurora（Serverless v2） | 0.5〜1 ACU、約3時間。ACU 単価は実績から約 $0.16/ACU-時間（$111.96 ÷（720 時間 × 平均0.97 ACU））の逆算 | 約 $0.5 |
| 一時 RDS db.t4g.small | $0.050/時間 × 3時間 | 約 $0.15 |
| gp3 20GB・I/O・ログ | 3時間分 | $0.1 未満 |
| 合計 | | 約 **$1**（推定） |

- 削除を忘れて24時間残した場合の上限は約 $3（一時 Aurora 0.5 ACU × 24 時間 約 $1.9、RDS $1.2）。
- 予算の枠（1回 US$1 以下の評価は確認不要）は、モデルの費用に対する承認で、この rehearsal には使わない。実行前にオーナーの指示が要る。

## 実装後に確定する項目（TBD の一覧）

- 移行 operator の入口と各段の command、step 名、receipt の `completed_steps`。
- 一時 DB で operator を動かす rehearsal 用の入口（本番 actor に触れないもの）。
- 受入後に Aurora へ戻す場合の条件と手順。
- pg client の入手（image に足すか、固定した別 image を使うか）。
- master（admin）URL を window の間だけ置く方式と、片付けの確認。
- `proof_flow_index` の再公開手順（本番で PFI が有効なら）。
- 通知 window の長さ。
