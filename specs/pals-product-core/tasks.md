# PALS product core: language tasks

WORKING checklist for CORE-007/008/015/016/017. Issue: [#229](https://github.com/AtsushiHosaka/pals/issues/229).

## オーナーの判断（2026-11-20）

画面の言語と出力言語は別の設定として保ち、統一しない。食い違いは正常である。2026-11-04 に入れた「統一」前提の記述（pals#230）は取り下げた。pals-api#42（`Accept-Language` から未保存アカウントの既定の出力言語を決める）は、下の OQ-2 が決まるまで進めない。

旧 OQ-3（画面の言語をサーバーに保存して端末間で共有するか）は統一を前提にした論点だったため、問わない。画面の言語は、現状どおり端末ごとの保存とする。旧 OQ-2（保存済みの出力言語を明示的な選択として扱うか）は、OQ-1 の案 D の判断に含めた。

## 調査結果（2026-11-04、コード読解のみ。本番DBと本番ログは未確認）

- 画面の言語は、端末の `pals.ui-language`（`pals-webfront/lib/uiMessages.ts:7`）に保存する。保存がなければ `navigator.languages` から決める（`components/UiLocaleProvider.tsx:15`）。サーバーには保存しない。
- 出力言語は、サーバー側の別設定 `account_output_language_preferences` にある。行がないアカウントは、常に `en` として扱う（`pals-api/app/domain/models/account_preferences.py:5`、`app/infrastructure/repositories/proof_requests.py:201`）。APIは `Accept-Language` を一切読まない。
- 設定画面は、画面の言語と出力言語を別々の部品で表示する（`components/AccountOutputLanguageSettings.tsx:164`、`165`）。出力言語が未保存のとき、設定画面は `en` を表示する。
- 要求ごとの回答言語は、`response_language()`（`pals-api/app/domain/response_language.py:85`）で決まる。依頼文の中の明示指定だけを検出し、依頼文の言語は見ない。検出がなければアカウントの出力言語を使う。この挙動は 2026-10-26 の pals-api #24 で入った。CORE-015 の旧記述（依頼文の言語を優先）と食い違ったまま、仕様は更新されていなかった。
- ゲストは、画面の言語をそのまま回答言語にしている（`GuestChat.tsx` の `useGuestChat(locale)`）。
- agent は `request.output_language` に従う。確認質問のプロンプトは `chat_runtime.py:164`、`proof_reuse.py:404` で出力言語を指定する。`output_language` が `en` なら、英語の確認質問になる。agent はこの値を上書きしない。
- 英語固定の確認文が2箇所ある。`pals-agent/pals_agent/proof_reuse.py:478`（流儀の確認 `Which reading of … applies?`）と `geometry_input.py:251`（幾何入力の確認の見出し）。Issue の質問文はこれらの定型文ではなく、モデルが生成した文である。
- 以上から、Issue の英語の確認質問は、その要求の `output_language` が `en` だったために生成されたと推定する。`en` になる経路は2つある。アカウントに保存行がなく既定の `en` が使われた経路と、以前に設定画面で `en` を保存した経路である。どちらかは、保存された要求の `output_language` を確認しないと決まらない（#236）。

元の症状は、画面の言語と出力言語を分けたままでも残る。原因は、出力言語が `en` だったことと、依頼文の言語を拾えていないことである。

## オーナーの判断（2026-12-17）

- 依頼文の言語（旧 OQ-1、案 C）: 依頼文が明らかに別の対応言語のときだけ依頼文の言語にする。数式だけ、短く曖昧な入力は設定のままにする。
- 新規アカウントの初期の出力言語（旧 OQ-2、案 2）: ブラウザの言語（`Accept-Language`）から決める。

判定の条件は `pals-api/app/domain/request_language.py`、境界はその単体テストで固定する。上の調査結果は、この判断を反映する前のコードの記録である。

## Tasks

- [x] 旧 OQ-1、OQ-2 をオーナーが決める（#229、2026-12-17）。
- [x] CORE-017: agent の英語固定の確認文2箇所を4言語にする（pals-agent#155）。
- [ ] #236: 本番の該当要求の `output_language` と、そのアカウントの出力言語の保存行（有無と値）を確認し、`en` になった経路を特定する。
- [x] CORE-015: `response_language()` と回帰テストを変更する（pals-api、未配備）。
- [x] CORE-016: API が `Accept-Language` から未保存アカウントの出力言語を決める（pals-api、未配備）。
- [x] テスト: 明示的に別の回答言語を指定したとき、その指定が優先される。
- [ ] テスト: 要求の回答言語が `ja` のとき、確認質問を含む学習者向けの文言が日本語になる。
- [ ] 配備後に、実際のブラウザで未保存アカウントの初期値と、日本語の依頼への回答言語を確認する。

## 未確認

- ゲストの選択中の言語を画面の言語にしている現状（上の調査結果）を、分離の方針の下でも維持するか。オーナーは確認していない。依頼文が明らかに別の対応言語のときは、ゲストにも CORE-015 の (2) を適用する。
- 本番の該当要求の `output_language`（#236）。
