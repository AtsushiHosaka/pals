# 引き継ぎ: seq48 の Recipe 再登録(2026-12-20)

> 2026-12-21 訂正: 「seq48 が最初の差し替え」は誤り。seq16 で一度差し替えて本番で再登録している。移行元は aws-v3、移行先は aws-v4。手順と予行の結果は pals-infra#566 の `host/private-runtime/RECIPE_READMISSION_PLAN.md`。

## 目的
seq48 で検証器を差し替えた直後に、保存済み Recipe が使えなくなる期間をなくす(または短くする)。オーナーは手順づくりと予行に進むことを 2026-12-20 に承認した。

## 現状(確認済み)
- 本番の検証器は `189b443`。seq48(`pals-agent@359be1f`)が最初の差し替え。
- Recipe の toolchain fingerprint は検証器のソース hash を含むため、差し替えると全件が `toolchain_mismatch` で対象外になる。
- `lake-manifest.json` の hash は現行と同じ `290f048c…`。新しい `pals_agent` archive の hash は `24d45329…`(pals-infra の固定値と一致)。
- 検証器の image build は通る(pals-infra#564、pals#695 でマージ済み)。ECR 公開と host 起動は未実施。
- 件数は 11/08 の記録で admitted 102、検索公開 20。現在の件数は未確認。
- `deploy.py` は警告を出すだけで、再登録の段がない。

## 読むもの
- `pals-api/app/release/recipe_toolchain_readmission.py`(inventory / plan / dry-run / admit / prepare-reviews / publish / report)
- `pals-infra/host/private-runtime/RECIPE_READMISSION_PLAN.md`(seq31 向け、本番未実行、R1〜R5 の予行案)
- `pals-infra/host/private-runtime/README.md` の「A new verifier hash changes the Recipe fingerprint」
- `pals-infra/scripts/deploy.py`(`verifier_pin` の警告の付近)
- pals#574 の 2026-12-20 のコメント

## 次の一手
1. seq31 向けの計画のうち、`deploy.py` の経路で使えない前提を洗い出す(受付停止の方法、operator container の起動、DB URL、mTLS)。
2. 実 Lean と使い捨て PostgreSQL で予行し、1件あたりの時間を測る。amd64 のエミュレーションでは Landlock が使えないので、`local-verifier-build.py` の native 版を使う。
3. 切替後に本番で実行する手順を用意する。

## 制約
- 本番への反映と本番 DB への公開は、オーナーの承認が要る。
- 有料の再レビューは先に見積もる(1回 US$1 以下の評価は確認不要)。
- 台帳にない SSM コマンドは本番に送らない。
- 変換器(lean-translator)は別チャット「Lean 静的説明の欠落手順を直す」が直している。触らない。固定値が変わると build のやり直しが要る。
- seq48 の設定は `~/.pals-deploy/config/deploy-seq48.json` と `flags-seq48.json`。

## このチャットに残る作業
残りの issue の棚卸しと、デザインシステムの確認。本番確認(pals#500・#318・#298・#233、配備後の #229・#232・#672・#418・#574)は Claude の担当(memory に記録)。pals-api#114 はオーナーの回答待ち。
