# Agentの失敗がない回に旧版を起動しない（2026-12-10）

旧CIでは、失敗ファイルの一覧が空でも出力に改行が残っていた。Gitはその空行を旧版のルートツリーとして扱うため、候補は失敗0件でも旧版のテストが広く実行された。旧版のpytestだけで93.67秒、GitHub Actionsの工程全体では96秒だった。

空行を除き、旧版で比較できるファイルが0件なら既存形式の空レポートを出して終了するようにした。比較が必要な経路では固定した旧版を使い、途中で失敗しても候補のチェックアウトへ戻る。実Git・uv・pytestで5経路を確認した。既存の判定テスト21件も通った。

変更後のGitHub Actionsでは候補全体と最終ゲートが成功し、旧版の工程は開始と終了が同じ秒だった。工程そのものの測定で、CI全体の短縮時間は算出していない。

[変更PR](https://github.com/AtsushiHosaka/pals-agent/pull/183) · [変更前CI](https://github.com/AtsushiHosaka/pals-agent/actions/runs/47550922554/job/145770209235) · [変更後CI](https://github.com/AtsushiHosaka/pals-agent/actions/runs/48479701012/job/148923948051) · [#595](https://github.com/AtsushiHosaka/pals/issues/595)
