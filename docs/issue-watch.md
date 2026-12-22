# Issue の返信でセッションを起動する

オーナーが open の Issue にコメントすると、この Mac の常駐スクリプトが Claude Code のセッションを起動する。監視中はモデルを呼ばない。

## 使い方

1. `status:needs-decision` の一覧が「自分の番」になる。
2. 指示をコメントする。合図の文字は要らない。
3. 起動すると Issue が `status:in-progress` になる。終わると返答がコメントされ、次の状態のラベルに替わる。

## 決まり

- 起動するのは、`AtsushiHosaka` が導入後に書き、`<!-- agent -->` を含まないコメントだけ。PR のコメントは対象外。
- 自動セッションは投稿せず、返答をファイルに書く。監視側が投稿し、そのコメント ID を対象から外す。`gh issue comment` と `gh pr comment` はセッションで禁止する（コマンド名での禁止なので、`gh api` までは止まらない）。
- 1コメントにつき起動は1回。編集しても再起動しない。実行中の Issue への返信は待たせ、終了後にまとめて1回で処理する。
- 同じ Issue の実行は1件。Issue をまたぐ同時実行数と、1日の件数は制限しない。
- 上限時間は見積もりの2倍（下限10分、上限120分、見積もりがなければ30分）。超えたら停止し、途中の状況を投稿する。
- 毎回新しいセッションで、作業場所は `.claude/worktrees/issue-<番号>`。権限は auto mode。
- セッションはデスクトップアプリの一覧には出ない。経過は `~/.local/state/pals-issue-watch/` のログで見る。
- Mac が起きていてログインしている間だけ動く。

## 導入と停止

```bash
bash pals-scripts/install-issue-watch.sh
```

```bash
launchctl bootout gui/$(id -u)/dev.pals.issue-watch
```

スクリプトを直したら、導入をもう一度実行する（常駐するのは `~/.local/state/pals-issue-watch/` のコピー）。
