# 外部の証明生成・Lean検証・説明を実装するタスク

2026-10-04。設計提案に対応する未着手のタスク。設計作成は、下記の実装・公開の完了を意味しない。

| ID | 完了を確認できる単位 | 要件 | 依存 | 検証 |
|---|---|---|---|---|
| EXT-T01 | 確認済みD1を反映し、D2の資源単価・計測単位・request cap・試行制限・不明receiptの期限・保持期間を確定する | 008, 010 | なし | 現行料金・履歴との差分を示す。検証時間・メモリ・失敗・同時実行を実測し、未設定値で受付できないことを確認 |
| EXT-T02 | 既存Cognitoを維持するCIMD対応の認可基盤を選定・実装し、両ホストでOAuthの相互運用を確認する | 001, 002, 004 | なし | [認証設計](authentication.md)に従い、実discovery、CIMD取得/SSRF/期限/完全一致、client対応表、S256、resource/aud、AS/token issuer、callback、scope、refresh rotation/再利用拒否、期限切れ、Web token拒否を確認。登録済みclientだけの試験でCIMD対応と表示しない |
| EXT-T03 | 接続grantとPALS設定画面を追加する | 002, 003, 004 | T02 | 実DBでowner/client分離、scope制限、上限、解除revisionと未失効tokenの拒否。ログインだけで実行許可が付かないことを確認 |
| EXT-T04 | 外部提出候補、専用の内部schema、trusted inspectorによる完全な型・公理の証拠を追加する | 005, 007, 011 | なし | 実Leanで正しいtheorem、引数付きFalseとexpected Falseの不一致、implicit binder/universe、未解決metavariable、sorry、任意公理、名前の隠蔽、複数宣言、禁止コマンド、未許可importを検査。source/harness/expected type/環境/公理/資源receiptの改ざんを拒否 |
| EXT-T05 | 共通token会計を三操作のoperationへ拡張し、quote、資源permit/receipt、job、所有者付きsource、idempotency、outboxを追加する | 006, 007, 008, 009, 010 | T01, T04 | 実PostgreSQLの並列受付、期間またぎ、quote期限/再使用、同じkeyの再送/別内容、rollback、commit応答喪失、未知receiptを確認。操作別の成功条件と全receiptで一度だけ精算、失敗ゼロ、cap超過・二重予約・遡及課金なしを検証 |
| EXT-T06 | reconciler、bounded verifier、永続execution ID/result照会とfencingを接続する | 005, 006, 007, 009, 011 | T04, T05 | 実queue/verifierでlease期限、配送重複、応答喪失時の元結果照会、保存失敗、timeout終端、有限のtransport回復、OOM、出力上限、子プロセス回収を確認。ソケット・秘密情報・workspace書換え・隔離回避を防ぐ |
| EXT-T07 | 三実行・五補助ツールをschemaとannotations付きで公開する | 001, 004, 006, 009, 011 | T03, T05, T06, T12, T13, T14 | MCP Inspectorと実ホストでschema、認証UI、開始とpoll、切断後再送、限定diagnostics、artifact ownerを確認。tool入力でowner/料金/パスを指定できないことを検査 |
| EXT-T08 | Webに同じquote/実行契約の三操作の専用入口、履歴、証拠表示を追加する | 003, 005, 006, 008, 012 | T03, T05, T06, T12, T13, T14 | 開始前の最大消費と残量、三操作の終端状態と実行経路、billing_pending/失敗ゼロ消費、枠不足、未対応、解除、期限切れ、自然言語との対応と独立QAを表示。再表示で検証や消費が増えないことを確認 |
| EXT-T09 | 既存課金との互換性と新規資源方針を確認する | 002, 008, 009, 010 | T01, T05, T07 | Webと両ホストが同じowner/契約/token残高を使う。USD・legacy・無償Pro・Freeを混ぜない。生成・検証・説明の並列受付でも残高超過なし。複合処理の別請求なし、accepted artifactの再利用で再検証なし。履歴不変、新契約なし、外部model usageの請求なしを実DBで確認 |
| EXT-T10 | 既存production admissionと公開入口を接続する | 001, 007, 011, 012 | T02, T06, T07 | 本物の認証とモデル/QA/verifierのadmission、追加schema readiness、HTTPS transportを確認。内部管理経路へ到達不可。natural-onlyでは形式工程を起動せず、未承認policy・未設定枠の操作は副作用なしで拒否 |
| EXT-T11 | 限定利用試験と停止・復旧を確認する | 001〜015 | T08, T09, T10 | 両ホストで本人の接続から三操作・結果取得まで通す。通常生成・自動検証・説明の各経路を実物で確認。チャネル停止後の既存処理回収とWeb読取り、解除/枠不足/解約後の扱い、秘密情報を含まない監視を確認 |

T02とT04は独立して調査できる。T01の確定前は資源価格や試行上限を入れた実行経路を公開しない。実接続に必要な設定が不足する場合は、代替の認証や偽の成功で完了扱いにしない。

## 生成と説明の実装を初期範囲に含める

| ID | 完了を確認できる単位 | 要件 | 依存 | 検証 |
|---|---|---|---|---|
| EXT-T12 | 新operationから既存の自然言語生成・検索・独立QAを呼び、結論種別と前提確認を保存する | 005, 008, 013, 015 | T05 | 実モデルとDBで証明、厳密な反証、前提不足、不確実、QA拒否を確認。最終本文hashとQAの結合、モデル全工程のpermit/receipt、失敗ゼロ、既存Web Send不変を確認 |
| EXT-T13 | accepted artifact adapterと説明・独立QAの全工程会計を追加する | 005, 008, 009, 014, 015 | T05, T06 | owner/hash/型/環境/公理の改ざんと未検証sourceを拒否。実Lean→説明→独立QA、line/excerptの一致、説明失敗時の別検証請求なし、有効な保存証拠を再利用した場合の再compileなしを確認 |
| EXT-T14 | 自動生成の厳密な対応判定と正式Recipe選択を接続する | 005, 007, 008, 013, 015 | T12, T13 | 実catalogでexact OpenMath、Draft digest/revision、proof method、alignment、toolchain/lifecycleを検査。候補なし/複数/typed非対応は理由付き通常生成、障害/hash不正は失敗。選択後のcompile拒否/timeoutにfallbackや修復なし。元の命題との意味レビュー、全工程の単一quote・上限・精算を確認 |
| EXT-T15 | 共通スキルとChatGPT・Claude用manifestを配布可能なパッケージにする | 001, 016 | T07の契約 | 公式形式、schema、ツール名、相対参照、remote接続先、秘密値を含まないアーカイブ、同じソースからの再現性を確認。パッケージ検査を実ホスト導入の代わりにしない |
| EXT-T16 | 両pluginを実ホストへ導入し、directory公開の条件を揃える | 001, 002, 016 | T02, T10, T11, T15 | plugin追加からPALS連携、スキル選択、三操作、結果取得まで確認。審査用metadata・利用規約・privacy・support・配布ライセンス・実演資料を揃え、申請と掲載を別に記録。手動MCP接続だけでは完了にしない |

T07の公開にはT12〜T14も必要になる。操作別のgateを持ち、実装が未完成の操作を成功するstubとして公開しない。既存の `token_capability_unavailable` を解除するだけでは全工程会計を実装したことにならない。

ChatGPTの推論利用枠やClaude Agent SDKをPALS内で利用する機能も別タスクにする。対象アプリの条件、本人の専用認可、ローカルと共用サービスの違い、tokenの保管、推論経路の制約が確認できるまで、このMCP接続の完了条件へ混ぜない。

| 要件の集合 | 主な設計箇所 | 必要な証拠 |
|---|---|---|
| 001〜004 | 共通adapter・Cognito・接続grant | T02, T03, T07, T11 |
| 005〜007 | 検証専用job・型/公理/環境・有限の実行 | T04〜T08, T10 |
| 008〜010 | 契約維持・資源方針・quote/冪等性 | T01, T05, T09 |
| 011〜012 | 内部経路・隔離・公開停止と回収 | T06, T07, T10, T11 |

生成・説明・自動切替の要件013〜015は[ツール契約](tools.md)に対応し、T12〜T14とT07〜T11で実物の証拠を確認する。
