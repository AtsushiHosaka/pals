# MiniへのCIMD追加配備

2026-10-04、Miniの配備担当向け。CIMDを接続確認専用で追加する手順である。実AWSの専用clientは作成済みだが、本手順による本番インストールとホスト接続は未実施である。

## 現行APIにCIMDの変更だけを重ねる

配備ソースの基準は `pals-api` の `c0062c38eb6bef3b470cb827a2ded869700fd051` とする。MacBookの作業ツリー全体はコピーしない。CIMD・外部ツールの専用moduleと、`main.py`・`bootstrap.py`の構成追加を使う。guest、analytics、supplemental usage、billing、reconcilerの別変更は含めない。

受渡し用ソースのファイルhashと基準との差分を検査し、そこでimageをbuildする。`artifact_digests()` と `api_source_tree_digest()` は、この配備ソースから計算する。後者はDockerがコピーするapp・docs・scriptsとpyprojectを対象にしており、MacBookの別機能を含む作業ツリーから計算しない。

## 最終コンテナを作成してから、同じIDを起動する

1. 既存の署名済み親manifest・signature、KMS keyと公開鍵の固定値、DBの親admissionを照合する。親台帳・会計fingerprint・23段階のregistryは変更しない。既存バックアップと通常APIへ戻す方法を確認する。
2. host/volumeの保護されたmarkerと、内容が `{}` の非権限用witnessを用意する。witnessは0600、同じinodeに書き込む。APIからは3ファイルを読み取り専用でbind mountし、環境変数のpathとmount先を一致させる。実mountのUIDとAPIの実行UIDも照合する。
3. 最終設定で `docker compose create api` を行い、まだ起動しない。実container ID・image ID・`pals-production`のapi label・標準hostnameを取得する。entrypointの追加は認めず、Cmdは `sh scripts/start-production.sh` を使う。
4. 新image、対象ソース、親admission、同じhost/volume/DB identityを含むchild manifestを既存の承認済みKMS keyで署名する。期限は最大1時間。下記installerは署名を検査した後、CIMD独立schemaとchild admissionを追加し、実containerのwitnessを書き込む。
5. `docker compose start api` で同じIDを起動する。`up`によるrecreateを挟まない。通常のDB readinessに加え、CIMDの署名・source・自身のhostname・読み取り専用witnessが受理されることを確認する。

| API内の環境変数 | 条件 |
|---|---|
| `PALS_CIMD_ENABLED` | `true` |
| `PALS_CIMD_CONNECTION_VERIFICATION` | `true` |
| `PALS_EXTERNAL_ENABLED` | `false` |
| `PALS_MAC_HOST_IDENTITY_PATH` | host markerの実mount先 |
| `PALS_MAC_DATABASE_VOLUME_IDENTITY_PATH` | volume markerの実mount先 |
| `PALS_CIMD_API_IMAGE_OBSERVATION_PATH` | witnessの実mount先 |

native originと専用clientの公開設定は[実接続の記録](cimd-connection-evidence-2026-10-04.md)を使う。資格情報やDB接続文字列はMiniに既にある別権限の設定を使い、チャットや受渡しアーカイブへ入れない。

installerは `app.release.cimd_oauth_production_release.apply_production_child` である。master・release・runtimeの別DB URL、親とchildのmanifest/signature、KMS verifier、実container ID、host/volume/witnessのhost側pathとAPI内の3 pathを渡す。production APIの通常起動はDDLを行わない。署名・権限・markerが不一致なら、guardを外して進めない。

childの項目は同moduleの `KEYS` に完全一致させ、installの `installed_child_manifest_sha256` は `null` にする。RFC8785で正規化した改行なしのbytesを作り、既存の承認済みKMS keyへ `Message=sha256(child_bytes).digest()`、`MessageType="DIGEST"`、`SigningAlgorithm="ECDSA_SHA_256"` を渡して署名する。installerへはDER bytesのsignatureを渡す。同じ署名を再試行に使えるよう、child bytesとsignatureを保管する。

作成直後のコンテナはrunningではないため、runningを要求する `observe_api_image()` は使えない。実Dockerの `.Image` を取得し、installerが最終containerの全契約を独立して再確認する。ホスト上に対象ソースをimportできるPythonとDocker CLIが必要で、KMSのSign・Verify・GetPublicKey権限を実際に確認する。三つのDB URLは同じhost・port・databaseへ接続する別権限のURLを使う。

rollbackには `action="rollback"` と、現在のchild manifestのSHAを `installed_child_manifest_sha256` に入れた新しい署名が必要である。childを終端状態にして通常APIへ戻す。CIMD schemaやデータは削除せず、親台帳も書き換えない。

## 公開と実OAuthは、Miniで正常起動した後に確認する

公開担当のexact path allowlist案と照合する。未認証 `/mcp` のchallenge、保護resource metadata、認可サーバーdiscovery、同意、native code交換、JWTとDB binding、初期化、一覧、全ツール実行の拒否を順に確認する。接続前後の会計行が一致することも検査する。

ChatGPTは既存ダイアログのcallback `x9i-KSQskPP4` を維持する。新規接続の同意は操作直前に本人へ確認し、初回パスワードは本人が設定する。refresh・失効まで通る前に、ホスト互換性の検証済みフラグを立てない。

childの暗号・権限・rollbackを含む17試験と、用途分離13試験は通過した。独立レビューで、source hash、containerとmountの照合、rollback対象の不一致拒否を確認した。ただし、実Miniで署名済み親からinstallerを通し、同じIDの起動とruntimeの正常受理まで確認する試験は残っている。
