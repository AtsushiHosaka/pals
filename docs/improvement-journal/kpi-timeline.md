# 指標の推移（時間・成功率・費用）

1行が1つの測定です。条件が違う行どうしは、数字を並べても改善率になりません。「条件」の列を必ず読んでください。新しい測定は末尾に足します（追記のみ）。費用の列は、合計と1枚あたりが混ざっていたため、各セルに単位を書きました（2026-11-09 に訂正）。詳細は各エントリ、数字の正本は[品質台帳](../quality-ledger/README.md)です。

| 日付 | 何を測ったか | 条件 | 成功 | 1枚あたりの時間 | 費用（推計。合計か1枚あたりかを各セルに明記） | エントリ |
|---|---|---|---:|---:|---:|---|
| 2026-11-03 | Mathlib命題ヒントの有無（Luna low、各腕12枚） | Luna low、ヒントあり/なし | 12枚中4枚でヒントのみ成功 | 未集計 | Luna 36実行の合計 0.265ドル（約0.0074ドル/実行） | [mathlib-statement-hints](entries/2026-11-03-mathlib-statement-hints.md) |
| 2026-11-03 | 同ヒントの有無（Terra、新しい12枚） | Terra、ヒントあり/なし | 両群とも11/12（差なし） | 未集計 | Terra 30実行の合計 1.861ドル（ベース腕の12実行は0.596ドル、約0.0497ドル/実行） | 同上 |
| 2026-11-07 | モデル比較・24枚（事前登録） | 修復上限6、各カード1回 | Luna low 12/24、Terra low 16/24、**Terra medium 21/24** | Terra low 100秒、**Terra medium 212秒** | 約0.05ドル/枚（Terra medium、推計） | [model-call-latency](entries/2026-11-07-model-call-latency-preregistered.md) |
| 2026-11-08 | 近道3種（呼び出しと route 選択の削減）、同じ12枚 | Terra medium、修復上限6、各1回 | 10/12（ベースも10/12） | 176→173秒（−2%、偶然の範囲） | 12枚で約1.16ドル（ベース腕。約0.10ドル/枚） | [pipeline-shortcuts](entries/2026-11-08-pipeline-shortcuts.md) |
| 2026-11-08 | Recipe 証明の few-shot、同じ12枚 | 同上 | 10/12（変化なし） | 176→174秒、初回Sketch通過 6/12のまま | 未集計 | [recipe-fewshot](entries/2026-11-08-recipe-fewshot.md) |
| 2026-11-08 | 説明の先行生成フラグ（最大19ペア） | Luna、意味審査→説明書き込みの区間のみ | — | 差（off−on）+1.0秒、95%区間[−2.1, +3.7]秒 | 3ペアの合計 約0.019ドル | [speculative-explanation](entries/2026-11-08-speculative-explanation.md) |
| 2026-11-08 | 機械修復（Sketch失敗の決定的修復）、同じ12枚 | Terra medium、修復上限6 | 10/12（変化なし） | 176→186秒（偶然の範囲）、初回に使えたSketch 6→12枚、修復 26→19回 | 12枚で約1.19ドル（全工程、台帳 1.193。約0.10ドル/枚） | [sketch-failure-repair](entries/2026-11-08-sketch-failure-repair.md) |
| 2026-11-08 | 命題の固定（Sketch/修復で命題を書き換え不可に）、同じ12枚 | 同上 | 10/12（変化なし） | 186→172秒（偶然の範囲）、食い違いの試行 14→0、呼び出し 97→82（機械修復のみの腕→命題固定） | 12枚で約1.12ドル（台帳 1.123。約0.09ドル/枚） | 同上 |
| 2026-11-08 | 保留24枚（機械修復＋命題固定の1腕） | Terra medium、修復上限6、各1回 | 23/24 | 平均113.5秒、中央値87.6秒 | 24枚で約1.25ドル（台帳 1.253。約0.05ドル/枚） | 同上 |
| 2026-11-08 | 本番の x² 連続性、High（各 n=1、seq27 配備後） | リリース担当の4件（High 2件、Medium 2件）、各 n=1 | — | High 2件: 138秒・143秒（原因は語彙表の取りこぼし。テンプレートに外れ、Sketch が49.7秒・55.4秒）。Medium 2件は別の事例: 52秒（テンプレートに当たる）、126秒（判定の問いで、意図的に外した。Sketch 33.9秒）。2026-11-09 に訂正 | 未集計 | [x-squared-structure-recognition](entries/2026-11-08-x-squared-structure-recognition.md) |
| 2026-11-09 | x² の短絡と固定説明（seq28 の本番実測 英語48.4秒・日本語68.6秒、見込みは算術のみ・実モデルなし） | Terra High、各 n=1 | — | 英語 48→約19秒、日本語 69→約22秒（見込み） | 未集計 | [x-squared-chat-fastpath-fixed-explanation](entries/2026-11-09-x-squared-chat-fastpath-fixed-explanation.md) |
| 2026-11-09 | 同日のベース腕（保留24枚、機械修復・命題固定なし）との対比較 | Terra medium、修復上限6、各1回。ベースは11-09深夜、処理あり腕は11-08夜の実行 | 23/24（ベースも23/24、差なし） | 164→113秒（−50秒、95%区間[−79, −20]。ただし時間帯・実行中の他作業が交絡し、設計用12枚では差なしのため効果とは断定しない）。修復上限3の机上計算: 成功 21→23/24（区間が0に接する）、149→104秒 | ベース 24枚で約1.37ドル（台帳 1.374、約0.06ドル/枚。上限2.5ドル内）、処理あり 24枚で約1.25ドル | [sketch-failure-repair](entries/2026-11-08-sketch-failure-repair.md)（同日のベース腕の節） |
| 2026-11-09 | スキーム論の易しい命題・腕a（Mathlibのみ）、M01〜M09（中間、予算で停止） | Terra medium、修復上限6、各1回、命題固定＋意味審査、Lean 4.35 | 7/9（上限3では5/9） | 中央値174秒（全実行）、113秒（成功のみ） | 9枚の合計 2.87ドル（推計。gpt-5.6-terra の単価で、gpt-6.1-terra の単価は未確認）。1枚あたりの中央値 $0.18 | [scheme-theory-frontier-measurement](entries/2026-11-09-scheme-theory-frontier-measurement.md) |
| 2026-11-09 | スキーム論の易しい命題と Frontier の取り込み（最終、上限10ドル）。腕a M01〜M16、腕b M07・M09・M14、腕c F01〜F08（C01・C02は予算のため未実行） | Terra medium、修復上限6、各1回、命題固定＋意味審査、Lean 4.35。ロード中央値8〜12 | 腕a 12/16（上限3では10/16、Wilson [0.51, 0.90]）、腕b 1/3、腕c 3/8（[0.14, 0.69]） | 全実行の中央値 腕a 255秒・腕b 747秒・腕c 343秒（基準120秒を超過）。成功のみ 144秒・198秒・40秒 | 合計 9.95ドル（試運転0.12ドル含む。推計: gpt-5.6-terra の単価で、gpt-6.1-terra の単価は未確認。上限10ドルとの比較は概算）。失敗が費用の68% | [scheme-theory-frontier-measurement-final](entries/2026-11-09-scheme-theory-frontier-measurement-final.md) |
| 2026-11-09 | スキーム論の易しい命題と Frontier の取り込み（第2予算4ドル、手当て2つの後）。C01・C02（腕a）、腕d F01〜F08（早期打ち切り＋範囲拡張）、c2 F01〜F03（同条件の繰り返し）。改善率は作らない | Terra medium、修復上限6、各1回、命題固定＋意味審査、Lean 4.35。ロード中央値10〜13 | 腕a合算 12/18（上限3では10/18、Wilson [0.44, 0.84]）、腕d 5/8（[0.31, 0.86]）、c2 1/3。成功への効果は保留 | 全実行の中央値 腕a合算309秒、腕d 80秒（失敗は360〜430秒）、c2（完了3回）41秒 | 合計 4.02ドル（推計、同じ単価の前提。上限4.0を0.02ドル超過）。腕d 1.75ドル、c2 1.07ドル、C01・C02 1.20ドル（いずれも合計） | [scheme-theory-frontier-measurement-second-budget](entries/2026-11-09-scheme-theory-frontier-measurement-second-budget.md) |
| 2026-11-09 | 命題ごとの最小 import（腕 c カード、実機。Mathlib のみ16枚 + Frontier を使う6枚） | Lean 4.35、`import Mathlib` と最小 import、各3回・温かい、他の作業が動く機械（1分ロード 7〜20）。モデル呼び出しなし | 文が通る Mathlib のみ 15/16 と Frontier 4/6（`import Mathlib` は全て通る。失敗は変数への dot 記法で、全 import に戻す前提） | 5.09→2.37秒（中央値、n=45、カード対の比 0.48）、常駐メモリ 5.8→2.7 GB、読み込み 10,974→3,673〜4,323 モジュール。Frontier の通った4枚: CPU 時間の比 0.47〜0.65、メモリ 6.1→3.0〜3.9 GB（負荷の高い機械、温かい） | 0 | [stacks-import-index](entries/2026-11-09-stacks-import-index.md) |
| 2026-11-10 | 命題固定＋機械修復（B）と無処理（A）の、同じ時間帯での交互 A/B（36 枚、2 周目 6 枚、計 42 組）。他の行と並べて改善率にしない | Terra medium、修復上限 6、各 1 回、カードごとに A/B を続けて交互の順で実行、`hint_ab.py`（意味審査なし）、Lean 固定版 v4.32.0-rc1、他セッションの背景負荷あり | 実行 37/42 → 38/42（差 +0.028 [0.000, +0.083]、効果は確認できない） | 166→146秒（−15.4 [−35.3, +3.9]、0 をまたぐので効果は確認できない）。呼び出し −1.47/枚 [−2.15, −0.79]、食い違い 0.55→0/枚 | 84 実行で 6.253 ドル（推計。A 3.466、B 2.786。約 0.149 ドル/組、予算停止） | [alternating-ab-freeze-repair](entries/2026-11-10-alternating-ab-freeze-repair.md) |
| 2026-11-11 | seq30 前の退行確認: pals-agent main `000da00` 対 本番 worker `427caf8`、既定経路、同じ14項目・各1回（同時実行） | Terra medium、実Lean 4.32.0-rc1、修復上限6、HTTP検証器なし | 両腕とも 13/14（食い違い 0）。初回コンパイル 5/14 → 8/14（区間 +0.000〜+0.429、p=0.25）。検出力は30ポイント差で約22%、40ポイント差で約51%（小さい悪化は見逃しうる） | p50 92.6 → 66.4秒、平均 136.2 → 135.3秒（差 −0.84秒、区間 −26.3〜+20.5）。どちらも目標30秒に遠い | 計測値 0.7267 → 0.7283ドル（14項目の合計、定価換算の上側の見積もり。両腕で約1.455ドル） | [seq30-agent-regression-check](entries/2026-11-11-seq30-agent-regression-check.md) |
| 2026-11-12 | 常駐 Lean(fork する zygote)の検証 1 回(方針検査+コンパイル+監査)。Mac は cold 対 常駐の同条件、Linux は本番イメージの一時コンテナ。判定は 16 件一致 | Lean 4.32.0-rc1、各 1 回、モデルなし。Mac は共有機・負荷 12〜23、Linux は 8 CPU | 判定の一致 16/16 | Mac 単独 p50 15.8→1.33 秒、10 並行 p50 35.9→1.80 秒。Linux: コンパイル 約3.0→0.8 秒、監査 0.5 秒(この PR に生データなし・未確認) | 0 | [resident-lean-latency](entries/2026-11-12-resident-lean-latency.md) |
| 2026-11-12 | 高速レーン(段階 0 を常駐上で): easy 13 + medium 5 題、各 1 回。通常経路(79秒)との題の重なりは 9 題だけで、改善率にしない | Luna/low、負荷 12〜18、並列 8 子、`exact?` の索引つき | verified 3/18(誤答 0)、通常経路へ 14 | 固定命題で答えた 2 題は表示まで 3.4・4.1 秒、形式化経由は 12.2 秒。形式化の中央値 5.5 秒 | 0.6 ドル未満(推計) | [fast-lane-e2e](entries/2026-11-12-fast-lane-e2e.md) |
| 2026-11-12 | 高速回答(統合呼び+3並列+常駐 Lean の競争+投機的な関所)と現行の通常経路を、同じ tuning の 20 題(新入生 12 + 学部 8)で。同時刻の交互実行ではない | 通常経路 Terra medium、修復上限 3、負荷 8〜13。高速回答 Luna none、`terse2` 関所、負荷 11〜13、2 回(計 40 件) | 通常経路 20/20。高速回答 21/40(誤答 0、目視)。10 秒以内に表示まで届いたのは 40 件中 18 件 | 通常経路 回答表示まで中央値 61 秒(最小 29 秒)。高速回答 6.2 秒(p90 10.5、最大 11.2)、検証済みまで 4.3 秒。落ちる 19 件は中央値 6.0 秒を使う | 通常経路 0.622 ドル(0.031/題)。高速回答 0.001 ドル未満/題(推計) | [fast-answer-vs-current](entries/2026-11-12-fast-answer-vs-current.md) |
| 2026-11-13 | 高速回答を初見の 24 題(tuning 分割の未使用分、easy 1・medium 12・hard 11)で 1 回。既存の解説レビューまで通す。調整に使った 20 題の数字とは並べない | Luna none、関所 `terse2`、3 並列、負荷 10〜20 | 答えた 4/24(解説レビュー込み)。Lean+関所を通ったのは 8/24。通った 28 組のうち依頼より弱い 1(関所は通過、解説レビューが却下) | 解説レビュー込みで表示まで 7.9〜10.0 秒(4 件)、レビューなしなら 8/24 が 10 秒以内。落ちる 13 件は中央値 7.9 秒を使う | 0.02 ドル(推計) | [fast-answer-faithfulness-unseen](entries/2026-11-13-fast-answer-faithfulness-unseen.md) |
| 2026-11-13 | 大学1年レベル dev_unseen 20 題の高速経路の測定（調整前 D1・F1、調整後 X1、通常経路 N1）。調整後は調整に使った後で初見ではなく、改善率にしない | 通常経路 Terra medium・修復上限 3（2026-11-11 実行）。高速 Luna none・各 1 回。D1・F1・X1 の実行日と revision は未記録 | 調整前 高速の回答 1/20（D1・F1。答えた題は別）、調整後 2/20（X1）。10 秒以内の表示は全て 0/20。通常経路 20/20 | 調整前+通常経路のリプレイの全体中央値 82.5 s（F1）。調整後の高速単独の総時間の中央値 13.39 s（X1。通常経路へ落ちた分を含まない。調整前の高速単独 D1 は 11.9 s）。通常経路の回答まで中央値 88.6 s | 通常経路 20 題の合計 0.7165 ドル、高速 20 題の合計 D1 0.0136・X1 0.0177 ドル（推計。F1 の高速は未計測） | [freshman-dev-unseen-measure](entries/2026-11-13-freshman-dev-unseen-measure.md) |
| 2026-11-14 | seq30の認証コンテキスト準備 | 親1ed5fff、通常API要求のヘッダー観測のみ | 1/1。追加の保護APIの404・前任ヘッダー照合は未達 | 未測定 | 有料質問なし、実請求未確認 | [seq30-alert-window-validation](entries/2026-11-14-seq30-alert-window-validation.md) |
| 2026-11-14 | seq30の実依存ローカル資格確認2 | 実DB・Lean・provider、ARM64、1件の送信から再読み込み | 1/1 accepted。本番受け入れではない | 未測定 | 合計0.038288ドル（台帳差分推計） | 同上 |
| 2026-11-14 | seq30の公式切り替え | 候補93521b22、計画de9f83e5、実AWS | 0/1。alerts-beginのValidationExceptionで利用停止前に終了 | 未測定 | 未確認 | 同上 |

## 指標の表に入らないエントリ

数字の比較ではないが、経緯の理解に必要な記録です。

| 日付 | 内容 | エントリ |
|---|---|---|
| 2026-11-07 | Lean の時間は elaboration ではなく起動と import が占める（`lake env` の起動だけで0.9〜1.4秒） | [lean-skip-verification-phase0](entries/2026-11-07-lean-skip-verification-phase0.md) |
| 2026-11-07 | `∀`/`∃` による Luna 失敗の予測は根拠が弱い（n=12、補正後 p≈0.06） | [difficulty-routing-offline-check](entries/2026-11-07-difficulty-routing-offline-check.md) |
| 2026-11-08 | 代数幾何の取り込み調査（Mathlib定数のみの11文のうち7文が通る。verified≠命題の忠実性） | [algebraic-geometry-intake](entries/2026-11-08-algebraic-geometry-intake.md) |
| 2026-11-08 | x² の検証結果キャッシュ（ローカルで約18秒→約1.3ms。x² 専用・未配備） | [x-squared-verifier-cache](entries/2026-11-08-x-squared-verifier-cache.md) |
| 2026-11-08 | 段別計測（#77）と注入対策（#78）の実装とレビュー対応 | [step-timing-and-injection-defense](entries/2026-11-08-step-timing-and-injection-defense.md) |
| 2026-11-08 | 本番の障害（seq27 cutover の停止、01:19〜08:19 JST） | [production-incident-seq27-halt](entries/2026-11-08-production-incident-seq27-halt.md) |
| 2026-11-09 | x² の検証結果キャッシュの有効化の段取り（検証器 image は必ず変わる。toolchain hash の導出は未確認） | [verifier-cache-enablement-plan](entries/2026-11-09-verifier-cache-enablement-plan.md) |
| 2026-11-10 | 訂正: 「本番の修復上限は3」は main の既定で、本番（seq29、配備物の読み取り）は6の見込み。コンテナ env は未確認 | [prod-repair-limit-correction](entries/2026-11-10-prod-repair-limit-correction.md) |
| 2026-11-10 | 机上試算: 時間・費用が失敗実行にどう偏るか、修復上限・早期停止の反事実（モデル呼び出し0回） | [offline-savings-analysis](entries/2026-11-10-offline-savings-analysis.md) |
| 2026-11-10 | 早期停止の専用終了理由（#91、既定 off）。既存の停止は API に拒否され、本番で働くのは harness 不一致だけ | [early-stop-terminal-reason](entries/2026-11-10-early-stop-terminal-reason.md) |
| 2026-11-10 | import plan を検証器へ接続（#92、既定 off、実モデル測定なし） | [import-plan-verifier](entries/2026-11-10-import-plan-verifier.md) |
| 2026-11-10 | 生成側の評価セット（約100題、調整70・保留30）と対比較ツール。Tier 0 の実 Lean 再検査を3件で確認（モデル呼び出し0、費用0） | [generation-eval-set](entries/2026-11-10-generation-eval-set.md) |
| 2026-11-10 | プロンプト4フラグの初回実測（Terra medium、tuning 28題/12題、US$2.33）: prefix キャッシュは hit 0（共通 prefix の対照も0）、束ねた腕の初回コンパイルは 20/28 同数・Tier 2 の最終成功は 11/12 同数で、検出できる差なし。出力は約15%短く生成は約3秒速いが、full import で Lean 検査が約2秒遅く、合計時間は同等。構造化欄は28/28で読めた | [prompt-flag-first-measurement](entries/2026-11-10-prompt-flag-first-measurement.md) |
| 2026-11-10 | Mathlib Archive/Counterexamples 113ファイルを既定プロファイルでコンパイル、公理確認（モデル0回） | Lean 4.32.0-rc1、Mathlib 8b62164、Leanは1プロセス | 113/113コンパイル、1,378 theoremの公理は標準3つのみ（sorryAx 0） | 未集計（1ファイル中央値2秒、合計267秒） | 0ドル | [library-manifest-archive-pilot](entries/2026-11-10-library-manifest-archive-pilot.md) |
| 2026-11-11 | 一般形 Recipe を Lean の単一化で具体化する lane(pals-agent#106、既定 off、モデル0回)。評価セットは fixtures で 0/100、元カード由来の未公開 Recipe を足して 7/100(恒等のみ)、探針は 2/15 から 15/15、時間 p50 約5秒(Lean 起動が床) | [general-recipe-lane](entries/2026-11-11-general-recipe-lane.md) |
| 2026-11-11 | Mathlib を書庫にする自動化ポートフォリオ(pals-agent#106、既定 off)と形式化1回(費用 推計 0.0087 ドル)。温(常駐 Lean)で100題中47題を Lean が証明(元カード由来の7題を除くと40題。形式命題が依頼より弱い1題を含むので、既知の不一致がないのは最大46題、除くと最大39題)。時間は Lean のポートフォリオ段だけ(`route=portfolio` の36題、`answered_s`)で p50 0.6 秒、形式化の呼び出しを含む24題は `answered_s` + 形式化の `seconds` で p50 4.3 秒、p90 6.7 秒、最大 8.3 秒(当初の 4.4/6.8 は分位の数え方の違いで訂正)。冷は起動が床で約4秒。形式化の忠実さは1題の誤りを検出 | [portfolio-lane](entries/2026-11-11-portfolio-lane.md) |
| 2026-11-11 | 段階0(pals-agent#106、既定 off): 2通りの形式化の一致+意味審査+構造語の表の関所、モデルなしの説明ひな形。100題で26題を10秒以内に回答(最大 9.4 秒)、誤答0(1人の確認)、62題は通常のパイプラインへ。関所の前は誤答1(斜体に `Field`)。`exact?` の冷起動の原因は索引構築(約12〜15 秒)と確認 | [stage0-gate](entries/2026-11-11-stage0-gate.md) |
| 2026-11-11 | 段階0の独立レビュー対応(pals-agent#106、895eb1a): 拒否リスト方式の検証器が許していた任意コード実行を、許可リスト文法とローカルのサンドボックスで修正。100題は 21題を10秒以内に回答(最大 9.2 秒、形式命題の誤答0。ただし説明文の欠陥が4題ある。生データと stage0-security-fixes に記録)、72題は通常のパイプラインへ。往復検査は敵対的9題を 9/9 拒否(意味審査は斜体に Field を見逃し)。被覆は 26題から 21題に低下 | [stage0-security-fixes](entries/2026-11-11-stage0-security-fixes.md) |
| 2026-11-11 | 段階0の往復検査(pals-agent#106、02adebd): 2回版 偽の承認 0/38・偽の却下 5/80、1回版 0/38・7/80(`reasoning: none` は偽の却下 30/80)。既定は2回版+審査 | [stage0-coverage](entries/2026-11-11-stage0-coverage.md) |
| 2026-11-11 | 段階0の closer 探針(48題、正例38・否定10): 正例 38/38(実験の 10/38、取り込み前の本レーン 25/38)、否定 8/10 を却下(残る2つは真の命題)。計算・可否の経路は形式化が空だった14題の回収 0 | [stage0-coverage](entries/2026-11-11-stage0-coverage.md) |
| 2026-11-11 | 段階0の100題通し(02adebd、負荷 15〜20): 18題を回答(10秒以内 15)、形式命題の誤答 0(説明文の欠陥は別)。前回の21題から減った。負荷は仮説で、低負荷の被覆は不明 | [stage0-coverage](entries/2026-11-11-stage0-coverage.md) |
| 2026-11-11 | 段階0の独立レビュー(2回目)対応(pals-agent#106、405f144): 2層の許可リスト、新しいプロセスでの再検査、RSS/CPU 監視、リクエストごとの新しいワーカー。100題は負荷 15〜33 で 12題を回答(前回 18、最大 10.3 秒、形式命題の誤答0。説明文の欠陥が4題あり、説明つきの正答は最大8題)。被覆の低下は負荷・起動の競合・`exact?` 除外を分離できていない | [stage0-review2](entries/2026-11-11-stage0-review2.md) |
| 2026-11-11 | Settings select chevron spacing: 5px → 17px visible inset in two local layouts; no answer-speed, accuracy or cost claim | [settings-select-chevron](entries/2026-11-11-settings-select-chevron.md) |
| 2026-11-11 | T2 生成レーン（No-Sketch・2候補競争・パッチ修復・並列説明、既定 off）。検証までの時間 p50 68.8→54.2 s、回答完成 p50 85.4→61.5 s。p50 30 s には未到達。n=14、1回、端末高負荷 | [t2-lane-first-measurement](entries/2026-11-11-t2-lane-first-measurement.md) |
| 2026-11-11 | Lean の並列 compile とメモリの実測（実 Lean、Mac/Docker、モデル0回）。メモリ4 GiB は cold で1本約40 s（8 GiB は約4 s）、2スロットは4 GiB では効かず8 GiB で10件キュー約20 s（1スロット約35〜46 s、4スロット約12 s）。2 CPU/8 GiB/2スロットを推奨、xlarge は10人同時＋2候補競争のとき | [lean-slots-measurement](entries/2026-11-11-lean-slots-measurement.md) |
| 2026-11-11 | T2 の5腕再測定（負荷15前後）: 並列レビュー・説明（nd_k2_par）は回答完成 p50 55.8→39.5 s だが nd_k2 と区別できない（n=14）。テンプレート＋補完は退行（最終成功 13→11/14、修復 6→20、費用 +68%）。Lean枠1は差なし。初回成功 7→13/14 は再現 | [t2-five-arm-measurement](entries/2026-11-11-t2-five-arm-measurement.md) |
| 2026-11-12 | T2 の低負荷再測定（実際は負荷11.5前後のまま）: nd_k2_par の回答完成 p50 95.8→40.0 s、p90 332.7→112.5 s（実測）。p50 30 s は実測で未達、Lean を3 sに切った推計で18.1 s。worker 配線は pals-agent#119（既定 off）。n=14、1回 | [t2-lowload-remeasure](entries/2026-11-12-t2-lowload-remeasure.md) |
| 2026-11-12 | 段階的 DSP レーン（骨格→ステップ別の並列証明、既定 off）。14題・1回・端末高負荷: 検証までの時間 p50 base 128 s、`nd_k2` 45 s、stepwise 89 s（p90 740 s）。stepwise は `nd_k2` より遅い（+149 s、p=0.043）。最終成功 12/13/13（差は検出できない）。報告された問題は3腕とも失敗（stepwise はモデルが補題のステップを見つけたが、別の分解で詰まった）。費用 US$0.94/0.78/1.29 | [dsp-stepwise-lane](entries/2026-11-11-dsp-stepwise-lane.md) |
| 2026-11-12 | 直接証明の構成別計測（常駐 Lean）: Terra low＋medium の同時レース（計算）で初回成功 25/28、成功した題の p50 約13〜14 s。Luna low は 3/14 で不採用、出力短縮は効かず。レースは未実測、修復込みの成功率は未確認。追記: 本番の形の実測（常駐 Lean、14題）で 13/14、回答完成 p50 20.7 s／p90 34.6 s | [t2-model-effort-race](entries/2026-11-12-t2-model-effort-race.md) |
| 2026-11-12 | 大学1年 dev_unseen 20題（異種レースにとって初見）、ワーカーの carry・再開経由、常駐 Lean＋往復1.1 s固定: 20/20 検証済み、回答完成 p50 26.6 s、p90 100.9 s、30 s 以内 11/20、10 s 以内 1/20。初回通過 11/20（通った題の回答完成 中央値16.9 s）、修復の9題は中央値96.9 s。弱い定理文 1件。US$0.60。単独 none は初回 5/20、low は 7/20 | [t2-freshman-dev-unseen](entries/2026-11-12-t2-freshman-dev-unseen.md) |
| 2026-11-13 | 大学1年レベルの未使用の題 40 題（調整用20・最終確認用20）を追加。既存集合の easy は使い尽くしだった（tuning 17 全て使用、held_out 8 のうち未使用で命題固定なしは 3） | [freshman-eval-items](entries/2026-11-13-freshman-eval-items.md) |
| 2026-11-14 | 高速な初回候補(PALS_FAST_FIRST_ATTEMPT、既定 off)を worker 経路で測定: dev_unseen 20 題の 10 秒以内は off 3 → 常駐 Lean ありの on 4 → なしの on 1。p50 は 29.8 → 33.4 / 33.1 s。tuning 14 題は 5 → 2。有効化は勧めない(n 小・負荷 5〜10・API 代用) | [fast-first-attempt-wiring](entries/2026-11-14-fast-first-attempt-wiring.md) |
| 2026-11-13 | 一般 Recipe の具体化の被覆（フラグ既定 off、pals-agent#126）: モデルなし 0/90、形式化 Luna 1 回つき 1/64（それも恒等の具体化）。誤採用 1 件を関連性検査で除去。届く範囲を決めるのは一般形の数でなく質問→形式命題の段。費用 US$0.02 | [general-recipe-instantiation-coverage](entries/2026-11-13-general-recipe-instantiation-coverage.md) |
| 2026-11-14 | スキーム論 10 題（新しい区分 algebraic-geometry-v1）を worker 経路で測定。命題のすり替えを防ぐ案内と検査で、依頼どおりの通過が 5/10 → 8/10（Lean が通った数は 9/10 のまま）。n=1 | [scheme-theory-e2e](entries/2026-11-14-scheme-theory-e2e.md) |
| 2026-11-14 | T2: 初回は low の1候補・失敗は medium で修復（cheap-first）と import/open の整形。dev_unseen 20題で回答完成30秒以内 9→12〜13/20、費用 US$0.032→0.012〜0.016/問。tuning 14題は 8→13/14。n=20、実 Terra、API 往復は固定1.1秒の代用、既定 off | [t2-cheap-first](entries/2026-11-14-t2-cheap-first.md) |
| 2026-11-14 | 回答の精度の回帰セット（10題）で前後を測定。v2 の x² 生成失敗 6/9→0/9（検査の不具合を修正）。v1 の終端拒否は 4/108→4/90 で変化なし。固定出力の QA は答えのない結論を 0/10 しか拒否せず、コードの検査が 8/10 を先に止める（誤検出 0/87）。pals-agent#127 | [answer-accuracy-regression-set](entries/2026-11-14-answer-accuracy-regression-set.md) |
| 2026-11-14 | PR #88 の審査指示を同じセットで測定: 固定出力で答えのない結論の拒否 0→10/10、誤拒否 2→1/20。ただし端から端まで90試行で終端拒否 6（v1 baseline 4/108）で総数は減らず（誤拒否の内訳は v1p88 が未分類のため、誤拒否が減ったかは未確認）。不採用、オーナー判断待ち | [pr88-review-instruction-measured](entries/2026-11-14-pr88-review-instruction-measured.md) |
| 2026-11-14 | Lean 検証後の意味の審査: 「明示的な N を与えよ」の ε-N の題は、Lean が N を与えない形では 16/16 却下、N を命題に含めると 5/6 承認、要求なしでは 16/16 承認。審査役の過剰な厳しさではなく形式化が要件を落としている | [semantic-review-explicit-n](entries/2026-11-14-semantic-review-explicit-n.md) |
| 2026-11-14 | 届くための一般形の調査（カードは作らない）: 35 個の一般形で 36/90（tuning 28、dev_unseen 8）、うち 28 題は G が題の命題そのもの。2 題以上に届く一般形は 1 個（2 題）。費用 0 | [general-forms-needed](entries/2026-11-14-general-forms-needed.md) |
| 2026-11-14 | スキーム論の第2回（11題 v2、Stacks の Tag 名指しを含む）。Tag を Mathlib の宣言に引く案内と未完成検査（pals-agent#134）で、依頼どおりの通過 6/11 → 9/11、Tag の3題は 226〜536 秒 → 41〜48 秒。T2 経路で p50 43 秒。n=1 | [scheme-theory-e2e-part2](entries/2026-11-14-scheme-theory-e2e-part2.md) |
| 2026-11-14 | T2: 30秒超の題の内訳（1回修復で通る 17.5%、2回以上 19%）と、最初の patch も low にする試み。patch は 20.1→7.7 秒、1回修復の題は 40.7→33.5 秒だが、全体の30秒以内は 11〜12/20（cheap-first は 12〜13）で、tuning は 11/14（13/14）。不採用。目標 16/20 は未達 | [t2-30s-late-items-and-cheap-patch](entries/2026-11-14-t2-30s-late-items-and-cheap-patch.md) |
| 2026-11-14 | T2: 初回失敗33件の分類（tactic 45%・未知の名前 21%・型 15%・構文 15%）と、修復2回以上の題は4題に集中。失敗の種類ごとの修復の指示は効果なし（patch 成功 15/30 対 14/30）。異種レース＋patch＋整形も30秒以内 13/20 で費用 1.5〜1.8倍。目標 14/20 未達、どちらも不採用 | [t2-failure-classes-and-repair-hints](entries/2026-11-14-t2-failure-classes-and-repair-hints.md) |
| 2026-11-14 | 要件（明示的な証人・指定された定義）を生成プロンプトに伝える指針（既定 off）: 回答が返る 11/12→9/12、却下 1→0、検証失敗 +3、費用 +43%。不採用 | [requirement-guidance-statement](entries/2026-11-14-requirement-guidance-statement.md) |
| 2026-11-14 | 意味の審査の不合格の理由コードを分離して保存（pals-api#106、公開応答は従来コードのまま、failure_reason を追加）。却下後の作り直しは Draft から再生成するだけで 8/8 が承認（理由を渡しても改善せず）。状態遷移の設計承認待ち | [semantic-review-reason-code-and-reformalize](entries/2026-11-14-semantic-review-reason-code-and-reformalize.md) |
| 2026-11-14 | 意味の審査で不合格の依頼を新しいジョブで1回だけ作り直す（pals-api#108、既定 off、マージ済み）。作り直しは Draft からの再実行で 8/8 承認の見込み（agent 側の測定）。API 経由の端から端までは未測定 | [semantic-review-reformalize-job](entries/2026-11-14-semantic-review-reformalize-job.md) |
| 2026-11-14 | スキーム論の第3回（同値4題 v3、Stacks 環境、検証環境の振り分け）。同値を両方向で述べる案内（pals-agent#136）で依頼どおり 1/4 → 4/4。StacksCore は手元で 116 秒でビルドでき、検証は既定より約 20% 遅い。n=1 | [scheme-theory-e2e-part3](entries/2026-11-14-scheme-theory-e2e-part3.md) |
| 2026-11-14 | 10 秒の時間の予算表(初回で通った題、dev_unseen): cheap-first は検証済みまで p50 9.3 s だが表示まで 19.7 s(解説の待ち 4.1 + 解説の出力レビュー 2.9 + 意味審査 1.9)。推論 none(初回・解説)は題の集合で向きが逆(dev 初回成功 13→7、tuning ≤10 s 5→9)で有効化は勧めない。表示の短縮は「検証済みを先に表示」の提案(未実装) | [ten-second-budget](entries/2026-11-14-ten-second-budget.md) |
| 2026-11-14 | 作り直し（pals-api#108）の前後をパイプラインで測定: 要件指定の題 12 実行で回答が返る 9/12→12/12、費用 +27%、却下された依頼は +106〜160 s。API 経由の端から端までは未測定（スタックを立てられない理由を記録）。有効化の手順を docs に | [reformalize-pipeline-before-after](entries/2026-11-14-reformalize-pipeline-before-after.md) |
| 2026-11-14 | 検証済みの命題を解説より先に表示(verified-first、既定無効): cheap-first と組み合わせた計算で、検証済みの命題(Lean が証明した命題)の表示まで 10 秒以内は dev_unseen 0/20 → 4/20、tuning 0/14 → 5/14(p50 21.3 → 14.4 s、20.3 → 13.2 s)。API #109 マージ済み、webfront #72 はドラフト(オーナー判断待ち)。10 秒目標には届かない | [verified-first-display](entries/2026-11-14-verified-first-display.md) |
| 2026-11-14 | seq30のIDトークン15分の期限に対応する通常更新経路を準備。実環境の読み取り照合1/1。実更新・本番受け入れ・時間短縮は未確認、実行承認待ち | [seq30-session-renewal](entries/2026-11-14-seq30-session-renewal.md) |

## seq30予行の追加測定

| 日付 | 何を測ったか | 条件 | 成功 | 所要時間 | 費用 | エントリ |
|---|---|---|---:|---|---|---|
| 2026-11-14 | seq30予行 7ef・マージ後success | local macOS・隔離した代用品・技術試行n=1 | 0/1（筋書きの成否） | case=221.158; wrapper=221.281秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 7ef・隔離再現 | local macOS・隔離した代用品・技術試行n=1 | 0/1（筋書きの成否） | run=160.476; total=162.268秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 8b19・診断変更後 | local macOS・隔離した代用品・技術試行n=1 | 0/1（筋書きの成否） | run=161.938; initial_capture=162.058秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 684・開発検証success | local macOS・隔離した代用品・技術試行n=1 | 1/1（筋書きの成否） | case=372.358; wrapper=372.487秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 03cc・success | local macOS・隔離した代用品・技術試行n=1 | 1/1（筋書きの成否） | case=328.837秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 03cc・fail-before-admit | local macOS・隔離した代用品・技術試行n=1 | 1/1（筋書きの成否） | case=381.699秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 03cc・expired-predecessor-fail-before-admit | local macOS・隔離した代用品・技術試行n=1 | 1/1（筋書きの成否） | case=363.945秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 03cc・fail-after-admit | local macOS・隔離した代用品・技術試行n=1 | 1/1（筋書きの成否） | case=392.429秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 03cc・crash-after-admit | local macOS・隔離した代用品・技術試行n=1 | 1/1（筋書きの成否） | case=370.167秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 03cc・expired-predecessor | local macOS・隔離した代用品・技術試行n=1 | 1/1（筋書きの成否） | case=359.778秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |
| 2026-11-14 | seq30予行 03cc・recovery-units-active | local macOS・隔離した代用品・技術試行n=1 | 1/1（筋書きの成否） | case=355.234秒（証明1枚の時間ではない） | モデル呼出しなし・その他費用未集計 | [seq30予行の権限修正](entries/2026-11-14-seq30-rehearsal-packaging.md) |

## seq30資格確認前の証跡確認

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-14 | ビルド証跡と認証契約の前提確認 | local macOS・親8b56f11・モデル未送信 | 準備失敗2、旧Web ID再現失敗2、新実証跡成功2、依存準備成功1、契約拒否1。異なる試行を合算した改善率は作らない | 最終実compiler canary 3141ms。全体時間未計測 | 52呼出し・台帳180904マイクロドルから不変。その他費用未集計 | [seq30ローカル証跡](entries/2026-11-14-seq30-local-provenance.md) |

## seq30契約修正後の予行と時計の再確認

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-14 | ce084 original success | local macOS・代用品・n=1 | 1/1（時間・回収を含む筋書き） | monotonic=319.724秒、次の開始までの壁時計600秒以内 | モデル呼出しなし・その他費用未集計 | [契約と時計の確認](entries/2026-11-15-seq30-runner-contract-wall-time.md) |
| 2026-11-14 | ce084 original fail-before-admit | local macOS・代用品・n=1 | 1/1（時間・回収を含む筋書き） | monotonic=378.651秒、次の開始までの壁時計600秒以内 | モデル呼出しなし・その他費用未集計 | [契約と時計の確認](entries/2026-11-15-seq30-runner-contract-wall-time.md) |
| 2026-11-14 | ce084 original expired-predecessor-fail-before-admit | local macOS・代用品・n=1 | 1/1（時間・回収を含む筋書き） | monotonic=358.422秒、次の開始までの壁時計600秒以内 | モデル呼出しなし・その他費用未集計 | [契約と時計の確認](entries/2026-11-15-seq30-runner-contract-wall-time.md) |
| 2026-11-14 | ce084 original fail-after-admit | local macOS・代用品・n=1 | 1/1（時間・回収を含む筋書き） | monotonic=389.621秒、次の開始までの壁時計600秒以内 | モデル呼出しなし・その他費用未集計 | [契約と時計の確認](entries/2026-11-15-seq30-runner-contract-wall-time.md) |
| 2026-11-14 | ce084 original crash-after-admit | local macOS・代用品・n=1 | 1/1（時間・回収を含む筋書き） | monotonic=374.444秒、次の開始までの壁時計600秒以内 | モデル呼出しなし・その他費用未集計 | [契約と時計の確認](entries/2026-11-15-seq30-runner-contract-wall-time.md) |
| 2026-11-14 | ce084 original expired-predecessor | local macOS・代用品・n=1 | 時間未検証（機能筋書きは成功） | monotonic=360.194秒、壁時計未検証 | モデル呼出しなし・その他費用未集計 | [契約と時計の確認](entries/2026-11-15-seq30-runner-contract-wall-time.md) |
| 2026-11-14 | ce084 original recovery-units-active | local macOS・代用品・n=1 | 時間未検証（機能筋書きは成功） | monotonic=414.333秒、壁時計未検証 | モデル呼出しなし・その他費用未集計 | [契約と時計の確認](entries/2026-11-15-seq30-runner-contract-wall-time.md) |
| 2026-11-15 | ce084 awake expired-predecessor | local macOS・代用品・n=1 | 1/1（時間・回収を含む筋書き） | 壁時計=317.882秒 | モデル呼出しなし・その他費用未集計 | [契約と時計の確認](entries/2026-11-15-seq30-runner-contract-wall-time.md) |
| 2026-11-15 | ce084 awake recovery-units-active | local macOS・代用品・n=1 | 1/1（時間・回収を含む筋書き） | 壁時計=357.803秒 | モデル呼出しなし・その他費用未集計 | [契約と時計の確認](entries/2026-11-15-seq30-runner-contract-wall-time.md) |

## seq30の認証準備2試行

2026-11-16に試行別記録を補完した。実施日は11月15日で、品質台帳の既存2行と同じ試行を示す。品質台帳の試行数は増やさない。本番受け入れ・数学の精度・改善率には換算しない。

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-15 | seq30認証contextの開始 | local macOS・親24d8f95・infra ce084f3・実セッション・n=1 | 0/1。一般コードで停止、原因未確定・unclassified | 未測定 | 有料モデル呼び出しなし・実請求未確認 | [認証開始確認](entries/2026-11-15-seq30-auth-readiness-start.md) |
| 2026-11-15 | seq30認証contextの観測診断 | local macOS・親24d8f95・infra ce084f3・実セッション・n=1 | 0/1。認証済みcontext未観測、原因未確定・unclassified | 未測定 | 有料モデル呼び出しなし・実請求未確認 | [観測診断](entries/2026-11-15-seq30-auth-readiness-diagnostic.md) |
| 2026-11-16 | seq30再開時のローカル依存先準備 | local macOS・親24d8f95・infra ce084f3・正規prepare・n=1 | 技術準備1/1。leftover0、headless認証・本番受け入れ未確認 | compiler canary2455ms（全体時間は未測定） | 52 calls・180904/700000μUSDを維持、新しい有料呼び出しなし・実請求未確認 | [ローカル準備](entries/2026-11-16-seq30-resume-local-readiness.md) |
| 2026-11-16 | seq30新seedの認証context開始 | local macOS・親24d8f95・infra ce084f3・候補b976・n=1 | 技術確認1/1。対象GETでBearer観測、本番API認可・受け入れ未確認 | 未測定 | 有料処理なし、確認時点52 calls・180904/700000μUSD、実請求未確認 | [認証開始確認](entries/2026-11-16-seq30-auth-readiness-recovered.md) |
| 2026-11-16 | seq30第3回ローカル資格確認 | local macOS・親24d8f95・infra ce084f3・候補b976・n=1 | 0/1、compile通過後に意味審査rejected。本番未切替、再送なし | 全体wall118.602秒、canary2429ms（回答時間ではない） | proxy差分0.039882 USD（8 calls）、実請求未確認 | [資格確認3](entries/2026-11-16-seq30-local-qualification-3.md) |


2026-11-16文書補足: [認証診断の実装出典](entries/2026-11-16-seq30-auth-instrumentation-provenance.md)を追記した。既存診断の実装と非公開記録の照合先を補ったもので、新しい測定値や試行数は追加していない。


## seq30の第4回ローカル資格確認

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-16 | seq30第4回ローカル資格確認 | local macOS・親24d8f95・infra ce084f3・候補b976・n=1 | 1/1 accepted。同じ取得の正規再照合もaccepted、本番受け入れは別 | 取得全体wall138.567秒（主担当の当時観測・回答時間ではない） | proxy差分0.034660 USD・内部11 calls、実請求未確認 | [資格確認4](entries/2026-11-16-seq30-local-qualification-4.md) |


## seq30の通知抑制作成失敗

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-16 | seq30正規apply | 親24d8f95・infra ce084f3・候補b976・n=1 | 0/1、ExpireDateの秒精度をAWSが拒否。利用停止前終了、通知抑制cleanup未完了 | alerts-begin 90.061秒、restore-check 415.087秒、停止区間null | 本番質問の新規送信なし、総額未測定 | [失敗記録](entries/2026-11-16-seq30-alert-minute-precision.md) |


## seq30の通知抑制期限修正

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-16 | 分精度と固定診断の回帰 | infra e803b4f・ローカル決定的検査一式n=1 | 1/1、旧版RED→alert58/controller146/packaging1成功。実AWSと本番受け入れは未確認 | controller全体334.750秒、全検査合計は未測定 | モデル・AWS呼出なし、総額未測定 | [修正記録](entries/2026-11-16-seq30-alert-minute-precision-fix.md) |


## seq30の放棄候補の配置回収

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-16 | 放棄したb976の正規配置回収 | AWS・親24d8f95・infra ce084f3・技術確認n=1 | 1/1。control4・compute3対象一致、両roleで不在読戻し確認。本番受け入れとは別 | 精密な全体wall時間未測定 | 新しい有料質問なし、総額未測定 | [配置回収](entries/2026-11-16-seq30-abandoned-candidate-cleanup.md) |

2026-11-16条件補足: [資格確認4](entries/2026-11-16-seq30-local-qualification-4.md)に、実requestの証明生成モデル・推論量、固定実装の審査/説明条件、設定上の修復上限と実使用回数未確認を追記した。既存取得の条件照合であり、新しい測定・費用・試行数は加えていない。

2026-11-16条件補足: [資格確認3](entries/2026-11-16-seq30-local-qualification-3.md)にも実requestのモデル・推論量・単一問題n=1と固定実装の審査/説明条件を追記した。第3回の保存済み修復0/上限6を他の取得へ流用せず、既存試行数と費用を維持した。


## seq30の累積ローカル予算ガード

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-16 | 累積1 USDの予約ガードと決定的回帰 | local macOS・親d7a8df8・6submodules初期化・技術bundle n=1 | 1/1。旧版5件中4失敗→修正後5件通過、正規suite Python214・Node16、skip0。途中sandbox43 errors/既存3skipも記録 | 全体monotonic39.700秒（担当agentの観測、製品回答時間ではない） | 有料モデル呼出しなし、総額未測定 | [累積予算](entries/2026-11-16-seq30-cumulative-local-budget.md) |


## seq30通知期限修正後の機能予行

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-16 | 通知期限修正後の7機能シナリオ | local macOS・infra3b31597・代用品・bundle n=1 | 機能bundle1/1、個別7件成功・各600秒以内・回収確認。全体600秒条件は未達、実owner/本番受け入れとは別 | 一式wall2548.159秒・monotonic2548.146秒 | 有料取得なし、総額未測定 | [予行記録](entries/2026-11-16-seq30-minute-rehearsal.md) |


## seq30新候補のモデル送信前の準備

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-16 | 新候補のsource・依存先・配置・認証開始の準備 | 親3b663576・infra3b31597・候補f20・非課金bundle n=1 | 技術準備1/1。host app/DB変更なし、auth operation0・seed不変。第5回と本番受け入れは未実行 | canary2152ms（全体時間は未測定） | 新しいモデル取得なし、71 calls/255446μUSD維持、総額未測定 | [準備記録](entries/2026-11-16-seq30-minute-preparation.md) |

| 2026-11-17 JST | seq30再開前の認証と前提確認 | 親3b663576・候補f20・非課金bundle n=1 | 0/1、observe停止・STS TokenRetrievalError、通常SSO認証待ち。新しい有料送信・利用停止なし | 未測定 | モデル送信なし、実請求未測定 | [再開記録](entries/2026-11-17-seq30-resume-auth.md) |


## seq30の検証環境回復と第5回取得

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 再準備時のlive build履歴確認 | local macOS・親3b663576・infra3b31597・候補f20・技術bundle n=1 | 0/1。履歴確認失敗を保持し、同source rebuildとfresh prepareで前提回復。製品分母に含めない | 全体時間未測定、回復時canary2588ms | 新しいpaid取得なし、総額未測定 | [履歴確認失敗](entries/2026-11-17-seq30-provenance-history-refusal.md) |
| 2026-11-17 | 第5回ローカル資格確認 | 同問題・terra/medium・同oracle・実依存先・製品取得n=1 | 1/1 accepted。正規再照合は同じ取得、記録時点の本番受け入れは別 | whole capture wall139.635秒（主担当の当時観測） | proxy差分0.037227 USD・内部12 calls、実請求未確認 | [第5回取得](entries/2026-11-17-seq30-local-qualification-5.md) |


## seq30のrestore-check停止

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 新候補の正規apply | 親3b663576・infra3b31597・候補f20・技術bundle n=1 | 0/1。restore-checkのtuple未確定で停止、根因unclassified。owner/cleanup解放、利用停止前 | restore-check156.472秒、adstat97.150/93.299秒、停止区間null | 新しいpaid本番質問0件、総額未測定 | [失敗記録](entries/2026-11-17-seq30-restore-check-failure.md) |


## seq30のnative inventory診断

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 診断CLI送信前検査 | 技術bundle n=1・host/state作成0 | 0/1。固定code拒否を保持、入力と旧validator互換性を修正。製品分母外 | 未測定 | paid/model calls0、総額未測定 | [初回失敗](entries/2026-11-17-seq30-inventory-diagnostic-preflight-failure.md) |
| 2026-11-17 | 実native inventoryの読み取り診断 | live13be88fc・3観測を含む技術bundle n=1 | 1/1。probe完了・appDBfalse。元の拒否は未再現で根因不明、finale4全体のlive検証ではない | offline最終5suite5.230秒、実診断全体は未測定 | paid/model calls0、local83calls292673μUSD維持、総額未測定 | [読取診断](entries/2026-11-17-seq30-inventory-readonly-diagnostic.md) |


## seq30の自動CI集約の記録補足

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 同branchの自動CI集約・既存結果の補足 | 同一head e4adbff・push/PR・4 jobsと検査範囲を保持 | push43998354835 cancelled、PR43998363240 success・4jobs成功。新測定・台帳分母追加なし | 削減秒数・負荷は未測定 | 未測定 | [CI集約](entries/2026-11-17-seq30-ci-aggregation.md) |


## seq30の第6回ローカル資格確認

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 第6回ローカル資格確認 | 親5e53・infra3f9・候補33447・同条件・製品取得n=1 | 0/1。同一requestの終端failed/lean_verification_failed、詳細unclassified。marker保持 | whole wall108.650秒（主担当の当時観測） | proxy差分0.034900 USD・内部8 calls、実請求未確認 | [第6回取得](entries/2026-11-17-seq30-local-qualification-6.md) |


## seq30の第7回ローカル資格確認

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 第7回ローカル資格確認 | 親5e53・infra3f9・候補33447・同条件・製品取得n=1 | 1/1 accepted。初回answered/送信1、保存・表示・reload契約を通過。第6回失敗は別記録 | whole wall137.443秒（主担当の当時観測） | proxy差分0.040194 USD・内部11 calls、実請求未確認 | [第7回取得](entries/2026-11-17-seq30-local-qualification-7.md) |


## seq30の通知rule読戻し失敗

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 候補33447の正規apply | 親5e53・infra3f9・技術bundle n=1 | 0/1。restore通過後begin/cancel読戻し失敗、通常cleanup完了・alert cleanup未完、利用停止前 | restore434.466秒、alerts-preflight1.259秒、begin2.086秒、cancel0.601秒、停止区間null | 新paid本番0、総額未測定 | [失敗記録](entries/2026-11-17-seq30-alert-readback-failure.md) |


2026-11-17追記: [通知ruleの早期取消](entries/2026-11-17-seq30-alert-readback-failure.md)は03:37 UTC頃にdeleted/readbackを確認した。同じ技術attemptの後続観測であり、上記のcycle失敗0/1と台帳の分母は変更しない。固定期限03:44 UTCを延長せず、新規ruleも作成していない。


## seq30の初回admission-status失敗

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 候補085dの正規apply | 親f00・infra847・技術bundle n=1 | 0/1。初回admission-status失敗、cleanup中の再確認passed・ownerとcleanup完了、利用停止前 | 初回57.390秒、再確認101.734秒。停止時間未測定 | 新paid送信0、総額未測定 | [失敗記録](entries/2026-11-17-seq30-current-tuple-failure.md) |

2026-11-17追記: [broker時刻の限定読み取り](entries/2026-11-17-seq30-current-tuple-failure.md)で、診断側のmode指定誤りによる初回拒否と、修正後のread_completeを両方保持した。brokerと失敗inventoryの時刻重複・競合候補の局所再現は、本番原因の確定や新しい測定行とは扱わず、上のcycle0/1を維持する。


## seq30の検証実行条件の整理

| 日付 | 何を整理したか | 条件 | 判断 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 変更境界・同一SHA・TTLごとの検証実行条件 | #379判断、既存policy維持、code/CI変更なし | 運用整理を採用。新測定・台帳分母追加なし、必須CI/本番受け入れ/復旧を維持 | 削減秒未測定、以前の全体10分未達を保持 | 未測定 | [運用整理](entries/2026-11-17-seq30-validation-boundaries.md) |


## seq30の資格snapshot読み取り修正

| 日付 | 何を測ったか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | 資格snapshot修正の対象技術検証 | infra15c54e2・実flock/模擬STS・bundle n=1 | 1/1。bad847 RED、修正版198件/0skip GREEN。本番原因・受け入れは未確定 | 対象suite2.167秒、短縮効果未測定 | 新paid0、総額未測定 | [修正記録](entries/2026-11-17-seq30-credential-snapshot-fix.md) |


## 回答反映とキュー送信の分離

| 日付 | 何を確認したか | 条件 | 結果 | 時間 | 費用 | エントリ |
|---|---|---|---|---|---|---|
| 2026-11-17 | API #111の送信・反映分離の実装試行 | 基点08cf8ac・候補c999de0・locked環境・unit77件＋実PostgreSQL9件 | 旧回帰4件RED、初期fixture失敗を保持、修正後86件成功・0skip。製品成功率には換算せず、20秒遅延時の反映p95は未測定、性能改善未立証 | 対象suite20.738秒。回答時間・短縮秒数ではない | 新規モデル呼び出しなし、総費用・削減額未測定 | [分離の実装試行](entries/2026-11-17-dispatch-apply-isolation.md) |


## 送信と反映の分離の性能実測

| 日付 | 確認したこと | 条件 | 結果 | エントリ |
|---|---|---|---|---|
| 2026-11-17 | 20秒送信遅延時の反映p95増分 | 実PG・完了fixture・制御queue、各arm20件×3burst | 旧request +20.147403秒→統合+0.023407秒、旧formal+20.113804秒→統合-0.024022秒。負値はばらつき。本番・10秒目標全体は未確認 | [性能実測](entries/2026-11-17-dispatch-apply-latency.md) |


## 同日の追加測定・通知配線

| 日付 | 試み | 結果と限界 | エントリ |
|---|---|---|---|
| 2026-11-17 | 接続先guard修正後の20秒送信遅延比較 | 旧request増分20.049274秒→統合0.006812秒、旧formal20.095772秒→統合0.006957秒。各3burst、本番未確認 | [再測定](entries/2026-11-17-dispatch-apply-latency-guarded.md) |
| 2026-11-17 | 別process通知とAPI反映 | 完了fixture更新前起点の局所上限n20/p95 0.066105750秒。実Lean・HTTP/render・本番未確認 | [確定通知](entries/2026-11-17-cross-process-settlement-signal.md) |

| 2026-11-17 | request長いポーリングのsource統合 | exact CI成功、認証取消時の枠残留を修正。本番性能未確認 | [画面取得](entries/2026-11-17-request-longpoll.md) |
| 2026-11-17 | 失敗済みrelease後処理source | 対象548件成功、exact CIと最終review確認中。live未実施 | [後処理](entries/2026-11-17-failed-release-repair.md) |

## 2026-11-18の再開と認証事前確認

| 日付 | 試み | 結果と限界 | エントリ |
|---|---|---|---|
| 2026-11-18 | 通常ログイン後のcanonical受け入れ再開 | 認証事前確認1試行がexit 2、質問・有料送信0。診断6要求は6試行へ換算せず、新seed待ち。本番受け入れ未完了 | [認証再開](entries/2026-11-18-canonical-auth-resume.md) |
| 2026-11-18 | 後処理sourceのfresh health修正 | 旧2件RED／新47件GREEN。新候補CIは引継ぎ時点で確認中、live IAM・host操作0 | [fresh health](entries/2026-11-18-fresh-repair-health.md) |
| 2026-11-18 | 認証更新後の単一送信に対する初回acceptance | 回答・実画面/reloadを観測したが、RUM POST3件を全abortしたwrite counterによりgate失敗。正式accepted不可。n1、先行認証確認と重複参照、金額未取得 | [受け入れgateの失敗](entries/2026-11-18-acceptance-observer-beacon.md) |
| 2026-11-18 | Identifier-kind select chevron spacing | Local Chromium, 1024px/375px, two viewport cases: inset 5px FAIL → 17px PASS, center error 0.5px; no production deployment or model/latency/cost measurement | [Identifier chevron](entries/2026-11-18-identifier-select-chevron.md) |
| 2026-11-18 | 図のsourceと実ブラウザ確認 | 3系統×2幅の6描画検査が通過。本番・実DB再取得は未確認、追加paid0 | [図の確認](entries/2026-11-18-figures-production-readiness.md) |
| 2026-11-18 | 復旧startup fenceのsource | 実FS31件・既存controller146件通過。consumer接続・Linux CI・本番は未確認 | [startup fence](entries/2026-11-18-admitted-recovery-startup-fence.md) |
| 2026-11-18 | 図付き回答の実DB保存・再取得 | 認証済み／ゲスト×2系統の4ケース成功。保存JSONB・HTTP再取得・所有者分離を確認。本番・Lean・実モデルは未確認 | [保存の回帰検査](entries/2026-11-18-figure-persistence-regression.md) |
| 2026-11-18 | 一般Recipeの承認済みsource統合 | API185・Agent249unitと実Lean2件が通過。網羅率・本番は未確認、追加paid0 | [記録](entries/2026-11-18-general-recipe-approved-source.md) |
| 2026-11-18 | 信頼の水準の保持・表示 | Web対象158件が通過。API保存・本番は未確認、追加paid0 | [記録](entries/2026-11-18-library-trust-retained-display.md) |
| 2026-11-18 | APIの信頼診断保存 | 対象229件・追加境界16件・guest9件は成功。重複あり、実DB・本番は未確認 | [記録](entries/2026-11-18-library-trust-api-persistence.md) |
| 2026-11-18 | trust付き履歴とSSEの照合 | 旧版で実再現、修正31件とexactCI成功。本番未確認 | [記録](entries/2026-11-18-library-trust-status-reconciliation.md) |
| 2026-11-18 | Recipe CI依存と重複削減 | API exactCI成功、Agent準備通過後fullsuite確認中。短縮率未測定 | [記録](entries/2026-11-18-recipe-ci-dependency-repair.md) |
| 2026-11-18 | API所有の候補検査接続 | 既定30秒は未達。明示90秒の機能3case成功を別条件で保持。本番・実DB未確認 | [記録](entries/2026-11-18-recipe-api-proposal-port.md) |
| 2026-11-18 | Linux/Mac検証の責務分割 | Mac全体検査失敗を保持。分割gate21unit成功、全体CI確認中 | [記録](entries/2026-11-18-recipe-ci-disjoint-partitions.md) |
| 2026-11-21 | 複数行 have の主張見出しの検査（pals#232、agent#152） | 6題×2反復、旧12/12・新12/12、平均14.1秒→13.9秒、30秒以内12/12。検査は一度も作動せず、改善も悪化も測れていない。費用0.028→0.032 USD（推計） | [見出し検査](entries/2026-11-21-claim-header-check.md) |
| 2026-11-21 | 節の間でも Lean の行を飛ばさない指示（pals#232、agent#153、既定無効） | 10題×3反復、引用に入らない行 14%→0.6%、対応しない引用 0/93→0/86、到達 29/29→29/29、平均17.8秒→17.9秒。Luna lowのみ。費用0.088→0.085 USD（推計） | [引用の被覆](entries/2026-11-21-cover-all-lines-instruction.md) |
| 2026-11-22 | 修復2回以上の題の最初の失敗の診断（pals#381、既存記録の再集計） | dev_unseen 80題・回を保存済みの記録から再集計（新規の実行・費用なし）。修復2回以上15件のうち存在しない補題名0、型の不一致3、tactic が閉じない7、構文4、その他1。成功率・時間の変化は未測定 | [最初の失敗の診断](entries/2026-11-22-381-first-failure-diagnosis.md) |
| 2026-11-24 | リアーキテクチャのベースライン: infra 重い CI の時間と取消し(pals#485) | 成功25件 wall p50 20.4分・最大33.6分。11-18〜24 の取消しはランナー実占有の19.8%(428/2,158分)、経過時間の51%。PR の動作テスト0本。計測のみ・費用なし | [ベースライン](entries/2026-11-24-rearchitecture-baseline.md) |
| 2026-11-24 | 計測スクリプトでベースラインを再取得(pals#485) | 5 repo の main、11-18〜24。infra 重い CI 成功73件 wall p50 20.8分、取消しの実占有19.8%。api/agent/web 3.6/3.7/4.6分。読み取りのみ・費用なし | [計測スクリプト](entries/2026-11-24-measure-codebase-script.md) |
| 2026-11-24 | gate の条件表の一元化(pals#486、pals-infra#256) | 判定に使う上限の数値リテラル定義 36→4(host 側のみ)、forward-only の手書き比較 4→0、記録検証 2→1、条件追加の変更ファイル 3以上→2。挙動不変。実行して初めて分かった失敗は未計測。費用なし | [条件表](entries/2026-11-24-gate-condition-table-486.md) |

## seq42の待機候補Sの復旧試験

| 日付 | 試み | 結果と限界 | エントリ |
|---|---|---|---|
| 2026-11-27 | SのDB承認後の障害から復旧（`c334c9a`） | 隔離OrbStackで1回。復旧処理が拒否され、通し試験は0/1件。Aの通知抑制は解除。所要時間・費用は記録なし | [復旧の停止](entries/2026-11-27-seq42-standby-reconcile-refusal.md) |
| 2026-11-27 | Sの復旧停止の原因を調査（`49f5fa7`） | 隔離OrbStackで1回。試験が復旧直前に発行した確認用SSMコマンドを安全検査が検知。Aの通知抑制は解除。所要時間・費用は記録なし | [原因の特定](entries/2026-11-27-seq42-standby-reconcile-diagnosis.md) |
| 2026-11-27 | ホスト確認を復旧後に移してSを復旧（`bcb830e`） | 隔離OrbStackで1/1件成功。復旧開始から通信先の再登録まで173.500秒、受入と後片付けの完了まで223.032秒。費用は記録なし | [復旧の完了](entries/2026-11-27-seq42-standby-reconcile-pass.md) |
| 2026-11-27 | 切替と復旧の実測を署名ゲートで再検証（`23957d6`） | 隔離環境でSへの切替282.512秒、前任への復旧216.767秒。証跡の取込と待機系4試行は通過。換算後の署名予算は超過 | [署名ゲートでの再検証](entries/2026-11-27-seq42-typed-window-intake.md) |

## seq43αの運用準備とseq44のAPI候補

| 日付 | 試み | 結果と限界 | エントリ |
|---|---|---|---|
| 2026-12-10 | 配備VMへの初回ジョブ割当 | 専用ラベルとの不一致で待機を中止。実行0/1件 | [割当失敗](entries/2026-12-10-deploy-runner-label-cancel.md) |
| 2026-12-10 | 配備VMの隔離を実ジョブで確認 | 1/1件、7秒。AWS資格の取得や切替は別検証 | [VM確認](entries/2026-12-10-deploy-runner-isolation-check.md) |
| 2026-12-10 | 固定SSM文書で本番を観測 | APIと証明ワーカーで2/2件。既存管理権限で実行 | [本番読み取り](entries/2026-12-10-prod-release-fixed-observer.md) |
| 2026-12-10 | 固定Cognito関数の読み取りを確認 | 正しい要求を許可し、対象の上書きを拒否。2/2件 | [更新条件](entries/2026-12-10-prod-release-fixed-refresh.md) |
| 2026-12-10 | seq44 APIの基準CI | Mac miniで1/1件、197秒。キュー待ちは含まない | [基準CI](entries/2026-12-10-seq44-api-baseline-ci.md) |
| 2026-12-10 | seq44 API接続プール候補のCI | Mac miniで1/1件、191秒。実配備は未実施 | [候補CI](entries/2026-12-10-seq44-api-pool-ci.md) |
| 2026-12-10 | 配備専用VMから本番STSを取得・更新 | 1/1件、310秒。初回トークンの失効待ちを含む | [本番STS](entries/2026-12-10-prod-release-vm-sts.md) |
| 2026-12-10 | 配備VMの初回Chromium起動 | 0/1件。作業ディレクトリへのアクセスを拒否 | [初回の停止](entries/2026-12-10-prod-release-vm-browser-refusal.md) |
| 2026-12-10 | 専用の作業場所でChromiumを起動 | 1/1件。ローカルの確認ページを読み込み | [再実行](entries/2026-12-10-prod-release-vm-browser-smoke.md) |
| 2026-12-10 | 受入専用アカウントの作成前照合 | 本番Cognitoの読み取り1/1件。予定したアカウントの不存在を確認 | [作成前照合](entries/2026-12-10-acceptance-provision-dry-run.md) |
| 2026-12-10 | 本番の受入専用アカウントを初回登録 | 1/1件。無効状態と確認済み状態を別の読み取りで確認 | [初回登録](entries/2026-12-10-acceptance-user-created-disabled.md) |
| 2026-12-10 | 発行関数に専用の同時実行枠を設定 | 0/1件。本番上限が10のためAWSが拒否 | [上限による拒否](entries/2026-12-10-acceptance-issuer-concurrency-refusal.md) |
| 2026-12-10 | 発行と失効の初回本番試験 | 1/1件。アカウントの無効状態と一時ファイルの削除を確認 | [本番の発行試験](entries/2026-12-10-acceptance-issuer-first-smoke.md) |
| 2026-12-10 | ホスト転送コマンドが上限を超過 | Mac miniの4試行ともホストのステージで停止 | [サイズによる停止](entries/2026-12-10-release-host-packet-size-refusal.md) |
| 2026-12-10 | ホストへの転送対象を絞って再試行 | Mac miniで2/4件。controlの実行時依存が不足 | [依存ファイルの不足](entries/2026-12-10-release-host-dependency-refusal.md) |
| 2026-12-10 | ホストの依存ファイルを復元して再試行 | ローカルのLinux・Dockerで4/4件 | [修正後のローカル試験](entries/2026-12-10-release-host-dependency-local-pass.md) |
| 2026-12-10 | 修正後のホスト試験をMac miniで実行 | 4/4件。ジョブは49秒 | [修正後のCI](entries/2026-12-10-release-host-dependency-ci-pass.md) |
| 2026-12-10 | AWSへLambda同時実行上限11を申請 | 0/1件。既定値を超える申請値を求められて停止 | [申請の拒否](entries/2026-12-10-acceptance-lambda-quota-refusal.md) |
| 2026-12-10 | 発行関数の排他と通常の発行・失効を本番確認 | 2/2件。専用アカウントの無効状態とロックの不存在を読み戻し | [排他試験](entries/2026-12-10-acceptance-issuer-lease-live.md) |
| 2026-12-10 | Mac miniでInfra候補の必須CIを通す | 4/4ジョブ。差分判定開始から必須チェック完了まで583秒 | [必須CI](entries/2026-12-10-infra-alpha-regression-ci.md) |
| 2026-12-10 | 配備VMの2つの短命資格で本番を読む | 2/2件。1ジョブで26秒 | [配備VMの受入準備](entries/2026-12-10-acceptance-workloads-ci.md) |
| 2026-12-10 | 試験用Gitを個別にコピーして回帰を比較 | 同じ173件を各3回。中央値53.81秒から32.83秒 | [試験用Gitの比較](entries/2026-12-10-infra-git-fixture-seed.md) |
| 2026-12-10 | 発行済みの固定関数で2台の稼働情報を読む | 2/2件。APIは8.77秒、証明ワーカーは8.22秒 | [読み取り専用関数](entries/2026-12-10-prod-runtime-observer-lambda.md) |
| 2026-12-10 | 親の固定コミットを更新した候補のMac mini CI | 回帰ジョブは3/4件。古い比較値で停止 | [固定コミットの検査](entries/2026-12-10-infra-parent-pin-regression.md) |
| 2026-12-10 | 親の固定コミットの参照をまとめて再確認 | Mac miniの回帰は4/4件。CI全体603秒、計画テスト321秒 | [修正後のCI](entries/2026-12-10-infra-parent-pin-fixed.md) |
| 2026-12-10 | 署名権限の分離を含む候補をMac miniで検査 | 回帰は3/4件。署名ゲートの比較対象が古く停止 | [署名ゲートの検査](entries/2026-12-10-infra-signer-fingerprint-regression.md) |
| 2026-12-10 | 署名前の固定読み取りと準備・署名ロールを本番で確認 | 2/2台の読み取り、29/29項目のIAM評価が一致 | [署名前の初回設定](entries/2026-12-10-presign-workloads-live.md) |
| 2026-12-10 | 署名ゲートの比較対象を修正してMac mini CIを再実行 | 回帰4/4件。差分判定開始から必須チェック完了674秒 | [再実行](entries/2026-12-10-infra-signer-fingerprint-regression.md) |
| 2026-12-10 | 計画テストを並列化してMac miniで実行 | 319秒から269秒。候補間にほかの変更あり | [計画工程の比較](entries/2026-12-10-alpha-anchor-and-ci-timing.md) |
| 2026-12-10 | 後続候補のMac mini回帰 | 計画工程の途中でGitHubとの通信が切断。原因は未確認 | [切断の記録](entries/2026-12-10-alpha-anchor-and-ci-timing.md) |
| 2026-12-10 | 本番イメージと配備専用VMの前任資料を照合 | レジストリ4/4件、VM上のハッシュ10/10件。配備ユーザーの書き込みは不可 | [前任の照合](entries/2026-12-10-alpha-anchor-and-ci-timing.md) |
| 2026-12-10 | 本番に固定SSM文書を登録 | 初回17/29件。12件はAWSの正規表現の上限で停止 | [記録](entries/2026-12-10-alpha-catalog-initial.md) |
| 2026-12-10 | AWSで拒否された固定SSM文書を修正 | 12/12件を追加。既存を含む30件の版とハッシュを照合 | [記録](entries/2026-12-10-alpha-catalog-retry.md) |
| 2026-12-10 | 観測用Lambdaを未登録候補で検証 | 1/1件を拒否。ホスト操作と署名は0件 | [記録](entries/2026-12-10-alpha-witness-negative.md) |
| 2026-12-10 | 固定文書の生成元を検証 | Mac miniの切替回帰1件が失敗。修正後に通過 | [記録](entries/2026-12-10-alpha-catalog-renderer.md) |
| 2026-12-10 | 切替スクリプトの分割元を検証 | Mac miniの切替回帰1件が失敗。修正後に通過 | [記録](entries/2026-12-10-alpha-step-bundle.md) |
| 2026-12-10 | 受入専用アカウントの無料枠を読み取る | 0/2件。再試行はHTTP 403。両試行とも専用セッションを失効 | [記録](entries/2026-12-10-alpha-acceptance-quota.md) |
| 2026-12-11 | 配備専用VMへの初回割り当て | 実行0/1件。登録ラベルの不一致で未割り当てのまま中止 | [初回を停止](entries/2026-12-11-alpha-release-runner-label.md) |
| 2026-12-11 | 個人SSOなしで候補を組み立て | 1/1件成功。ジョブ13秒、組み立て2秒。通しの配備時間は未計測 | [組み立て](entries/2026-12-11-alpha-live-candidate-assembly.md) |
| 2026-12-11 | 受入専用ユーザーのブラウザー無料枠検査の初回 | 0/1件。HTTP 200の後、古い比較先で判定停止。無料枠は未確認 | [記録](entries/2026-12-11-alpha-billing-browser-initial.md) |
| 2026-12-11 | 本番Webで受入専用ユーザーの無料枠を確認 | 1/1件。稼働版が一致し、無料枠あり。セッション失効済み | [記録](entries/2026-12-11-alpha-billing-browser-confirmed.md) |
| 2026-12-11 | 計画テスト6ファイルの直列実行 | 164/164件。6ファイルのローカル実行270.067秒 | [測定](entries/2026-12-11-seq43alpha-plan-ci-sequential.md) |
| 2026-12-11 | 同じ6ファイルを2つずつ並列実行 | 164/164件。6ファイルのローカル実行153.833秒 | [測定](entries/2026-12-11-seq43alpha-plan-ci-parallel.md) |
| 2026-12-12 | Mac miniのCIランナーを3並列にし、空きメモリで開始を待たせる | 実機は未測定。待機のテストは上限付きの待ちに修正 | [記録](entries/2026-12-12-ci-runner-three-parallel.md) |
| 2026-12-12 | post-requestをトークンプランの無いアカウントに対応 | テスト66件通過、実APIは未確認 | [記録](entries/2026-12-12-post-request-free-plan.md) |
| 2026-12-12 | 一時プロセスによる切替中止の対策 | CI通過、実hostは未確認 | [記録](entries/2026-12-12-inventory-transient-process.md) |
| 2026-12-12 | 一時的な通信エラーの再試行 | CI通過、AWSは未確認 | [記録](entries/2026-12-12-release-transient-retry.md) |
| 2026-12-12 | 予備候補SとMac向けの未使用経路を削除 | CI通過。予行と本番は未確認、時間の効果は未計測 | [記録](entries/2026-12-12-remove-standby-and-mac-paths.md) |
| 2026-12-13 | seq45の切替2回の停止と原因 | 本番は無停止で未更新。事前検査を2つ追加、次の試行は未確認 | [記録](entries/2026-12-13-seq45-cutover-preflight.md) |
| 2026-12-13 | seq45の切替（本番1回） | 停止約6分、切替の実行25分19秒。成功 | [記録](entries/2026-12-13-seq45-cutover-success.md) |
| 2026-12-14 | seq45を利用中のアカウントで確認（1件） | 生成・描画・再読み込みは成功。約110秒で完了（モデル80秒、Lean4秒） | [記録](entries/2026-12-14-seq45-current-account-acceptance.md) |
| 2026-12-14 | 下書きの有無の比較（9対） | 検証まで p50 85.9→79.8秒、初回成功 3/9→4/9。対の平均差は0秒（直接生成で240秒の打ち切り1件） | [記録](entries/2026-12-14-dsp-vs-direct-ab.md) |
| 2026-12-14 | NATインスタンス化後のAWS費用 | 平常日 12.4→12.9ドル（旧Gateway残置） | [記録](entries/2026-12-14-aws-cost-after-nat-instance.md) |
| 2026-12-14 | 下書きの有無の比較（30対） | 検証まで p50 89.5→65.4秒、成功 29/30→27/30（時間の対の差は p=0.13、判定基準に未達） | [記録](entries/2026-12-14-dsp-vs-direct-30.md) |
| 2026-12-14 | 下書きありと直接生成の同時実行（30題） | 中央値 DSP 79.9秒、直接 29.6秒、同時 29.6秒。採用基準は満たすが、同時実行下の直接側との差は平均8.4秒 | [記録](entries/2026-12-14-dsp-direct-race.md) |
| 2026-12-14 | 旧NAT Gatewayと固定IPの削除 | 削除後の監視は異常なし、planは変更0件。削減額は未測定 | [記録](entries/2026-12-14-nat-gateway-delete.md) |
| 2026-12-14 | 生成APIが失敗したジョブのリクエスト回数(修正前後) | 偽の通信層、ローカル検証モード、修復上限3、各条件1回 | — | 未集計 | 0ドル。リクエスト回数は枠切れ4→1、429が続く場合12→3(本番の削減額は未確認) | [記録](entries/2026-12-14-provider-failure-no-repair.md) |
| 2026-12-14 | 意味審査の修正（agent#188）の実モデル確認 | 曖昧な質問1問、候補5件、`attempt()` 経路 | 2次元版の誤再利用 修正前9/10、修正後0/50。正しい有限和版の再利用は2/10 | 審査のみ中央値 約5〜7秒 | 合計0.619ドル（推計） | [recipe-judge-terra-check](entries/2026-12-14-recipe-judge-terra-check.md) |
| 2026-12-14 | 再利用候補の語彙順位に回答も使う | 陽性の言い換え237問、カタログ13/23/32件、モデルなし | 正解が上位5件: 221→232、217→228、216→222（/237） | 変化なし | 0 | [local-rank-answer](entries/2026-12-14-local-rank-answer.md) |
| 2026-12-14 | 閉じた agent#27 のカードを固定版Leanで検査し直して取り込み | 3,322件、ローカル、モデルなし | 警告なしで通過 3,246件（残り76件は linter の警告のみ） | 8並列×20件束で約27分 | 0 | [textbook-cards-reverify](entries/2026-12-14-textbook-cards-reverify.md) |
| 2026-12-15 | HTTP要求1回の子プロセス起動（pals-agent#193） | Docker、arm64、1 CPU、モデルなし、各20回 | 全回成功 | 中央値 243ms→26ms（間隔0.5秒）、94ms（連続） | 0 | [latency-breakdown-http-child](entries/2026-12-15-latency-breakdown-http-child.md) |
| 2026-12-15 | 直接生成の初回の推論量（予備の選別） | Terra、修復6回、180秒、7題の対 | medium 6/7、low 7/7、none 6/7 | 中央値 91.4秒、21.1秒、72.9秒 | 実行全体で0.835ドル以下 | [first-effort-and-answer-timing](entries/2026-12-15-first-effort-and-answer-timing.md) |
| 2026-12-15 | 検証後の意味審査・解説・解説の審査 | Luna、検証済み6件を順に実行 | 6/6 | 中央値 2.9秒、7.2秒、2.0秒 | 2回の合計0.024ドル | 同上 |
| 2026-12-15 | APIの速度issue(#110・#111・#112・#117)の現行版測定と修正(修正前後) | ローカルPostgreSQL 16、代役の検証器、各条件1回、pals-api#180は未配備 | — | 未集計 | 0ドル。SSEの配信遅延の中央値106ms→1.1ms、10候補の完了は30.55秒→30.48秒(差は小さい) | [記録](entries/2026-12-15-api-speed-issues.md) |
| 2026-12-15 | 画面の取得・再描画・待ち表示の修正（pals-webfront#129、未配備） | チャットの回答表示 379→276ms、回答20件の画面で56文字入力のScriptDuration 約5秒→43〜52ms。本番ビルド、100ms遅延の模擬API、headless Chromium、表示時間は5回の中央値。モデルなし、費用0 | [記録](entries/2026-12-15-web-read-render-wait.md) |
| 2026-12-15 | 受付の振り分けの推論量とモデル | 依頼31件と29件、sol medium / sol low / luna low、このMac、未配備 | 経路: sol 29/29、luna 85/87（2回目） | 中央値 sol medium 3.2秒、sol low 3.1秒、luna 1.4秒（1回目） | 合計0.241ドル（推計、事前判定6件を含む） | [intake-parallel-intent](entries/2026-12-15-intake-parallel-intent.md) |
| 2026-12-15 | 照合審査と振り分けの並列化（pals-agent#194、未配備） | 依頼10件を直列と並列で各1回、luna low + terra low と sol medium、このMac | 経路10/10 | 振り分け完了まで 7.7→3.8秒（中央値） | 合計0.171ドル（推計） | [intake-parallel-intent](entries/2026-12-15-intake-parallel-intent.md) |
| 2026-12-16 | 受付の第1陣: 課金の準備確認のキャッシュとclaimのSQL削減（pals-api#181、未配備） | 条件: ローカルPostgreSQL 16、先行リクエスト10件、12回。結果: claim SQL 44→25文、準備確認 33→10文（模擬）。時間: claim SQL時間 4.8→約3ms、準備確認 7.4→1.4ms。費用0 | [intake-round1](entries/2026-12-16-intake-round1.md) |
| 2026-12-16 | 受付の第1陣: 件数先行と記録の後回し（pals-agent#195、未配備） | 条件: 模擬（API呼び出しと件数取得を各0.3秒、モデル0秒）。結果: 経路は不変。時間: 照合審査経路 2.45→2.13秒、説明経路 4.87→3.94秒。費用0 | [intake-round1](entries/2026-12-16-intake-round1.md) |
| 2026-12-16 | 受付の第2陣: 事前判定の重ねと早期確定（pals-agent#196、未配備） | 条件: モックの遅延、1/20で各1回。結果: 事前判定の終了が約14.8→10.2秒（振り分けの並列は有効）。費用0。provider失敗時に再利用回答が失敗する穴が残る | [intake-round2](entries/2026-12-16-intake-round2.md) |
| 2026-12-16 | 受付の第2陣: 照合審査の出力短縮（不採用） | 条件: 26件を各1回、このMac、実API。結果: 期待どおり24→23件、誤再利用0、時間中央値4.59→4.46秒。費用は推計US$0.47 | [intake-judge-output](entries/2026-12-16-intake-judge-output.md) |
| 2026-12-16 | 再利用の順位付けでLaTeX表記を記号に統一（pals-agent#202、pals-api#188、未配備） | 条件: モデルなし、237問。結果: 上位5件の正解がagent 32件で222→229、api 33件で223→226、api 150件は213のまま。評価の候補は大半が命題だけ | [entry](entries/2026-12-16-rank-latex-symbols.md) |

## 閉じたPRから取り込んだ記録（2026-12-06〜12-11）

| 日付 | 対象 | 結果と条件 | エントリ |
|---|---|---|---|
| 2026-12-06 | Leanの証明項から省略された手順の根拠を復元 | 固定13題の127手順で不足46件から0件。JSON出力は両版13/13題。時間と費用の比較なし | [証明手順の根拠](entries/2026-12-06-proof-trace-justification-coverage.md) |
| 2026-12-06 | 独立版で既存ベンチマークを追加確認 | JSON出力は追加36/36題。不足は523手順中100件。前回の13題は全127手順の英文が一致 | [独立版の検証](entries/2026-12-06-standalone-proof-explanation-breadth.md) |
| 2026-12-11 | 停止処理のタイムアウト試験 | Mac上のPython 3.12.13で変更前後を各1回計測。いずれも18/18件通過、69.804秒→61.893秒。一部の実行時間が重なったため、短縮幅は目安 | [測定](entries/2026-12-11-seq43alpha-ci-timeout.md) |

## seq44の配備方式の試験

| 日付 | 試み | 結果と限界 | エントリ |
|---|---|---|---|
| 2026-12-10 | Caddyの起動 | 0/1件。権限を削った実行環境で起動に失敗 | [Caddyの実行権限](entries/2026-12-10-web-rollout-caddy-capability.md) |
| 2026-12-10 | 内部ブリッジでの観測開始 | 0/1件。ホストに公開するポートの読出しで停止 | [内部ブリッジの観測](entries/2026-12-10-web-rollout-internal-bridge.md) |
| 2026-12-10 | Webの切替と復旧 | 1/1件。隔離環境でHTTP 200が63/63件、切替確認1.288秒、復旧確認2.034秒 | [切替と復旧](entries/2026-12-10-web-rollout-proof.md) |
| 2026-12-10 | 最終コードでのWeb切替 | 1/1件。隔離環境でHTTP 200が62/62件、切替確認1.273秒、復旧確認2.100秒 | [最終確認](entries/2026-12-10-web-rollout-repeat.md) |
| 2026-12-10 | PostgreSQLへの接続再利用 | 8並列で接続先PID数64→5、p95 10.21→13.54 ms。アプリとAuroraは未測定 | [API接続プール](entries/2026-12-10-seq44-api-pool.md) |
| 2026-12-10 | PostgreSQLへの接続再利用の先行比較 | 8並列で接続先PID数64→5、p95 10.41→13.13 ms | [先行比較](entries/2026-12-10-seq44-api-pool-initial.md) |

## seq44に向けたCIの重複削減

| 日付 | 対象 | 結果と条件 | エントリ |
|---|---|---|---|
| 2026-12-10 | Agentの旧版比較 | 候補に失敗のないGitHub Actionsの一例で、96秒の工程が変更後は同じ秒のうちに終了 | [Agent](entries/2026-12-10-seq44-agent-anchor-ci.md) |
| 2026-12-10 | Webの単体回帰 | 重複128件を削減。全体の2,481件に対象が含まれることを収集で確認 | [Web](entries/2026-12-10-seq44-web-ci-dedup.md) |
| 2026-12-10 | APIの実DB回帰 | 必須4件と後段6件を実PostgreSQLで実行し、10件とも通過 | [API](entries/2026-12-10-seq44-api-ci-dedup.md) |
| 2026-12-10 | infraの重複収集 | 対象7ファイルを413件から306件に削減。ローカルで56.053秒から49.528秒 | [infra](entries/2026-12-10-seq44-infra-collection.md) |

## 回答審査の調整

| 日付 | 対象 | 結果と条件 | エントリ |
|---|---|---|---|
| 2026-12-17 | 回答審査の拒否理由を根拠つきにする移植（pals#252、不採用） | gpt-6-luna low、固定39件×3。誤りの承認 12/75→3/75、正しい証明の拒否 6/42→7/42 | [記録](entries/2026-12-17-qa-grounded-rationale-port.md) |
| 2026-12-17 | 「〜で表せ」の結論に式を求める（pals-agent#210、未配備） | gpt-6-luna low、3題×3。到達 8/9→8/9、中央値 11.4→16.2秒（原因は判断できない） | [記録](entries/2026-12-17-express-result-order.md) |
| 2026-12-17 | 回答審査が値を計算し直してから判定する（pals-agent#212、未配備） | gpt-6-luna low、未使用の固定25件×3。誤りの承認 11/39→3/39、正しい出力の拒否 9/36→1/36 | [記録](entries/2026-12-17-qa-stated-value-check.md) |
| 2026-12-19 | 簡素化した経路の初回リリースと host の再起動（pals#450） | 本番、内容を変えないリリース、各1回 | 停止: リリース6分45秒、再起動後の回答処理約6分50秒。手作業の復旧なし。受入の回答170秒 | [記録](entries/2026-12-19-release-route-first-run.md) |
| 2026-12-21 | lean-translator 9ee260b の更新(ローカル357題、旧24cb01e と比較) | 使い捨てのローカル環境、モデル呼び出しなし、各1回 | 検証通過336題は新旧とも保存・取得でき、厳密に満たしたのは332→334 | 抽出 中央値14.1秒、最大32.3秒。根拠のない手順は固定100題で49/644→1/643 | 0 | [記録](entries/2026-12-21-seq48-lean-translator-local-verification.md) |
