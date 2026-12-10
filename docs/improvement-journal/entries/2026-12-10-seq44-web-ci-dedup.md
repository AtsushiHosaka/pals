# Web CIで単体テストを二度実行しない（2026-12-10）

Webの単体テスト4ファイル128件を個別に実行した後、同じ設定で全体を再実行していた。変更前の実CIでは、個別の実行に7秒かかっていた。

個別ステップを削除した。固定ロックファイルで依存関係を導入して全体を収集し、172ファイル2,481件に対象4ファイル128件が残っていることを確認した。変更後のCI所要時間は未測定。

[変更コミット](https://github.com/AtsushiHosaka/pals-webfront/commit/c067a68da6e69375c888667ce071c8acdedf5ab6) · [変更前CI](https://github.com/AtsushiHosaka/pals-webfront/actions/runs/47599248486/job/145923407488) · [#595](https://github.com/AtsushiHosaka/pals/issues/595)
