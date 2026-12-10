# タイムアウト試験の待ち時間を短縮（2026-12-11）

同じ停止処理のテスト18件を、Mac上のPython 3.12.13で変更前後に1回ずつ実行した。変更前は69.804秒、変更後は61.893秒で、両方とも18件が通過した。試験はローカルで一部の実行時間が重なったため、短縮幅は目安とする。

変更後は、子プロセスがシグナルを受け取れる状態になってから実際のタイムアウトを発生させる。プロセス群への終了通知、通知を無視した場合の強制終了、実行記録を引き続き確認する。変更したのはテストの待ち方。本番切替の所要時間は未計測。[Infra #509](https://github.com/AtsushiHosaka/pals-infra/pull/509) [手元の試験変更](https://github.com/AtsushiHosaka/pals-infra/commit/016ff12)

Mac miniでは同じ18件を含むファイルが30.355秒から19.455秒になった。対象の回帰ジョブ全体は8分24秒と8分29秒で、両コミットには別の変更も含まれる。[変更前のCI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48592934247/job/149317991409) [変更後のCI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48599402317/job/149341971405)
