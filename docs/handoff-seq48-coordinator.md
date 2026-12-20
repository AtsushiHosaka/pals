# seq48 統括の引き継ぎ (2026-12-21)

## オーナーの指示
このチャットの系統が seq48 の統括。他のチャットと連携して進め、長くなったら統括を次のチャットへ引き継ぐ。issue を進め、たくさん検証し、lean-translator を導入して多数の問題で確かめる。インフラ費用は下げられるところまで下げる。定期的に巡回する(30分ごとの CronCreate はセッション限りなので、引き継ぎ先で作り直す)。出力は日本語。

## 担当表
| 担当 | session | 内容 |
|---|---|---|
| 統括 | local_21ccd992-d689-4f5f-85d1-45f0b887ec35 | 巡回、PR のマージ、オーナーの承認の取りまとめ |
| recipe-readmission | local_2e157199-dbe8-4e0c-b8c2-a3f7ec79c5da | Recipe 再登録の手順と予行 (`handoff-seq48-recipe-readmission.md`) |
| lean-translator-48 | local_b9938c99-8e03-40e0-ba83-ce97aea91b4e | 根拠のない 48 手順の説明 (lean-translator#12) |
| lt-integration | local_2ee0f777-9496-489a-aed9-2fb5e9a7a628 | translator の導入と大量の問題での検証 (pals#574) |
| aws-cost | local_6eda5ca3-6b4b-448a-95cd-16c58e05b184 | 固定費の削減 (pals#676) |

## 承認と制約
- 本番への反映、本番 DB への公開、本番への SSM、資源の削除はオーナーの承認が要る。
- 有料の評価は 1 回 US$1 以下なら確認不要。
- 次リリースは検証器と DB 変更も含めて一度に出す。設定は `~/.pals-deploy/config/deploy-seq48.json` と `flags-seq48.json`。

## 2026-12-21 01:20 JST 時点の残り
- lean-translator#12 はマージ済み(main 9ee260b)。固定100題で根拠のない手順は 1/644。固定値の更新は lt-integration に依頼済み。
- Recipe 再登録の手順と予行は完了(102件)。pals-infra#566 は main を取り込んで CI 再実行中。緑ならマージする。run は本番へ SSM を送るので、オーナー承認後。
- aws-cost は AWS SSO の期限切れで実測が止まっている(`aws sso login --profile pals-prod-member` はオーナーの操作)。
- オーナー待ち: 1Password と Chrome 拡張のサインイン(本番確認が止まっている)、pals-api#114、design.palschat.site の Cloudflare 設定、agent#147 と webfront#73 の固定参照・token の判断。
- 本番確認(統括の担当): pals#500・#318・#298・#233、配備後に #229・#232・#672・#418・#574、ほかに #39・#560。
- 親の submodule 参照は未更新(webfront#161・#162、infra#565、agent#217)。候補を固定するときにまとめて上げる。agent を上げると検証器の固定値に影響するので、`pals-agent@359be1f` との関係を先に確かめる。
