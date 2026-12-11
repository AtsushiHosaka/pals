# 自前 GitHub Actions ランナー（Mac mini 版）

private repo（pals-infra, pals-api, pals-webfront）の CI を、家の Mac mini の OrbStack 上で動かすための構築・運用ツールです。
オーナーがほとんど管理しなくても、重くならず、溜まらず、止まったままにならないことを優先しています。repo と machine の対応は
`config/` の表だけで決まるので、別プロジェクトの repo も同じ手順で載せられます。

## 構成

```
MacBook（gh でログイン済み）                 Mac mini（M1 / 16 GB / 494 GB、常駐）
  bin/ci-mini ── ssh（Tailscale）──────────▶  ~/pals-ci/host/mini.sh
    ・GitHub の操作（登録 token、               ├─ launchd: host/ci-watchdog.sh（5 分ごと）
      一覧、削除）はここで gh を使う            └─ OrbStack VM（上限 8 GiB / 4 CPU）
    ・token は ssh の標準入力で machine へ            ├─ machine pals-ci-1（docker.io 独立）
                                                      │    infra-rel / api-rel / web-rel（-mini）
                                                      ├─ machine pals-ci-2（docker.io 独立）
                                                      │    infra-pr / api-pr / web-pr / infra-rel2（-mini）
                                                      └─ machine pals-ci-3（docker.io 独立）
                                                           infra-rel3（-mini）
```

| 場所 | 中身 |
| --- | --- |
| `config/machines.conf` | machine ごとの CPU・メモリ・ディスク上限と同時ジョブ数（`max_jobs`） |
| `config/runners.conf` | ランナー 8 個（machine、repo、名前、追加ラベル、Linux ユーザー、docker、sudo） |
| `config/legacy.conf` | 置き換える MacBook 側のランナー 10 個（切り替えと片付けに使う） |
| `bin/ci-mini` | MacBook で打つ統括 CLI |
| `host/` | Mac mini 側。`mini.sh`（ci-mini から呼ばれる）、`ci-watchdog.sh`、`notify.sh`、`host-setup.sh`（sudo で 1 回）、`install-watchdog.sh` |
| `vm/` | machine 内（`/opt/pals-ci`）。`provision.sh`、`add-runner.sh`、`remove-runner.sh`、`hooks/`、`cleanup.sh`、`health.sh`、`pause.sh`、systemd の unit と timer |
| `tests/` | `lint.sh`、`vm-unit.sh`、`host-unit.sh`、`selftest.sh`（使い捨て machine での通し試験） |

ラベルは現行と同じ `pals-release` と `pals-pr` です。workflow は変えません。ランナー名は移行中に旧ランナーと衝突しないよう `-mini` を付けています。
古い `pals` ラベルだけのランナー 3 個（`pals-ci-infra`、`pals-ci-api`、`pals-ci-web`）は、各 repo の直近 60 run でジョブを取っていなかったので移しません。

pals-infra のリリース用ランナーを machine ごとに 1 個に分けているのは、`tests/host_harness/run.sh` が固定タグの image
（`pals-infra-host-harness:local`）を build・削除するためです。同じ docker エンジンで harness のジョブが 2 つ走ると互いを壊します。

## 設定（MacBook）

`~/.config/pals-ci/ci-mini.conf`（repo には入れない）に接続先を書きます。Tailscale の名前か 100.x のアドレスを使い、`.local` は使いません。

```sh
CI_MINI_HOST=<user>@<Tailscale の名前または 100.x のアドレス>   # 鍵認証
```

Mac mini の非ログイン ssh では `orb` が PATH にありません。スクリプトは `~/.orbstack/bin` と
`/Applications/OrbStack.app/Contents/MacOS/bin` を絶対パスで PATH に加えています。

## 資源の上限

- OrbStack 全体: メモリ 8 GiB、CPU 4（`host-setup.sh`）。Mac mini は 16 GB で、2026-12-05 時点で swap を 5 GB 中 4.2 GB 使っていました。
- machine ごと: CPU 3、メモリ 4 GiB、ディスク 60 GiB（pals-ci-3 は 40 GiB）。いずれも `orb create` の上限です。
- メモリの受け入れ制限: job-started hook は、VM 全体の `MemAvailable` がリリース用で 2048 MiB、PR 用で 1024 MiB に満たない間はスロットを取りません。
  待ちは `timeout-minutes` に数えられるので、180 秒（`MEM_WAIT_MAX_S`）で打ち切って開始します。同時に始まる job は同じ空きを見るため、厳密な上限ではありません。
- pals-infra のリリース用の同時実行は 3（各 machine に 1 ランナー）。VM は空きで 1.9 GiB を使い、このランナーのピークは 1.7 GiB（2026-12-11 実測）なので、4 は載りません。
- job ごとのメモリは `bin/ci-mini logs <machine>` の `pals-ci-job-mem`（machine 全体のピーク）で確認します。
- 同時ジョブ数: pals-ci-1 と pals-ci-2 は 2、pals-ci-3 は 1（`max_jobs`）。1 だと、長い job の後ろで待つ短い job が workflow の `timeout-minutes`（待ち時間も数える）に達して cancel される（2026-12-05 の pals-webfront で実際に起きた）ので 2 にしています。job-started hook が `flock` のスロットを取るまで待ち、待っている間は 60 秒ごとにジョブのログへ書きます。
  2 時間待っても空かなければ、そのジョブを理由つきで失敗させます（`SLOT_WAIT_MAX_S`）。
- ランナーの systemd service には `Restart=always`、`RestartSec=10`、`TasksMax=4096` を drop-in で付けています。
- swap: OrbStack の VM が zram とディスク swap を持っているので、machine の中には追加しません。

## 溜まらない仕組み

| いつ | 何を |
| --- | --- |
| ジョブ開始（hook） | `~/pytest-*` と `pals-agent` の symlink を消す。ディスク逼迫なら積極的に掃除してから開始する |
| ジョブ終了（hook） | 自分の `_work/_temp`。ほかにジョブが無ければ、24 時間より古い docker の不要物を消す |
| 毎時（timer） | 古い `/tmp`、`~/pytest-*`、ジョブ中でないランナーの `_temp`、7 日より古い `_diag` |
| 毎日 04:15 JST（timer） | 上に加え、apt cache、journal（200M）、14 日使っていない action、docker の古い不要物、ジョブ無しで 12 時間以上動いている container |
| 逼迫時 | 使っていない docker の image・volume・build cache をすべて、action cache をすべて |

docker を消す前には必ず、machine 内のどのランナーもジョブを実行していないことを確かめます（`Runner.Worker` の有無とスロットの印）。
確かめられないときは消しません。消している間は排他ロックを持ち、その間に始まったジョブは job-started hook で待ちます。
docker のログは `max-size 10m`、`max-file 3`、journald は 200M に制限しています。
OrbStack のディスクは btrfs を `discard` 付きでマウントしているので、消した分は自動で macOS に返ります（machine 内の `fstrim` は権限が無く使えません）。

### Mac のディスクガード（watchdog）

Mac mini のディスクは 494 GB で、ほかのデータと共用です。watchdog は Mac の空きを 5 分ごとに見て、3 段階で動きます。

| 空き | 動作 |
| --- | --- |
| 80 GB 未満 | 各 machine に逼迫の印を付け、積極的な掃除を実行する。掃除後も 80 GB 未満なら通知する |
| 50 GB 未満 | ジョブ中でないランナーの service を止める（ジョブは GitHub で待つ）。ジョブ中のものは終わってから止める。通知する |
| 30 GB 未満 | さらに、始まったジョブを job-started hook で失敗させる（新規ジョブを受けない）。通知する |

空きが 60 GB（50 + 10）以上に戻ると、ランナーを自動で再開し、復旧を通知します。値は Mac mini の `~/.config/pals-ci/watchdog.conf` で変えられます
（`HOST_MIN_FREE_GB`、`HOST_PAUSE_FREE_GB`、`HOST_REFUSE_FREE_GB`、`HOST_RESUME_MARGIN_GB`）。

## 勝手に直る仕組み

- machine 内の `pals-ci-health.timer`（5 分ごと）: 止まった runner service の起動、応答しない docker の再起動、listener のログが 2 時間更新されないときの再起動。
  同じものの再起動は 15 分に 1 回までです。GitHub が登録を拒んでいるとき（削除された等）は再起動では直らないので、通知だけにします。
- Mac の `ci-watchdog.sh`（launchd、5 分ごと）: OrbStack と machine が止まっていれば起動し、各 machine の health を Mac の時計つきで実行します。
  VM の時計が 5 秒以上ずれていれば、OrbStack 自身の docker で `--cap-add SYS_TIME` の container を使って合わせます（machine の中からは VM の時計を設定できません）。
  前回の実行が続いていれば今回は飛ばし、ログは 1 MB × 3 世代で回します。

## 通知

Mac mini の `~/.config/pals-ci/notify.conf`（repo には入れない）に、どちらか一方を書きます。無ければ watchdog のログにだけ残ります。

```sh
NOTIFY_URL=https://ntfy.sh/<topic>       # 本文を POST（ntfy 互換）
NOTIFY_CMD='cat >> ~/pals-ci-alerts.txt' # 本文を標準入力に渡すコマンド
```

同じ内容（数値の違いは同じとみなす）は 6 時間に 1 回までです。異常から戻ったときは「recovered」を送り、次の異常はすぐ送ります。

## 再起動と FileVault

FileVault は有効のまま、自動ログインは使いません。OrbStack と watchdog はログイン中のユーザーで動くので、停電などで再起動すると、
誰かが Mac mini を解錠してログインするまで CI は止まります（ジョブは GitHub で最大 24 時間待ちます）。
計画再起動は `sudo fdesetup authrestart` で行います。次の起動だけ FileVault の解錠を省くので、ログイン後に CI が自動で戻ります。

## 移行の手順（SSH がつながってから、MacBook で）

```sh
cd ci/self-hosted
bin/ci-mini doctor            # 1. 接続、macOS、メモリ、ディスク、OrbStack、電源設定
bin/ci-mini setup-host        # 2. オーナーが表示されたコマンドを 1 回実行（sudo。pmset、OrbStack の上限）。その後 orb stop && orb start
bin/ci-mini create-machines   # 3. pals-ci-1 / pals-ci-2 を作り provision
bin/ci-mini register          # 4. 7 ランナーを登録し、online とラベルを確認
bin/ci-mini install-watchdog  # 5. launchd に watchdog を登録
bin/ci-mini status            # 6. 並行運用: 旧 10 個と新 7 個がどちらも online。ジョブは先に取った方へ行く
                              # 7. 実際の PR で pals-infra・pals-api・pals-webfront の CI が新ランナー（-mini）で 1 回ずつ通るのを確認
bin/ci-mini cutover           # 8. 確認だけ（dry run）
bin/ci-mini cutover --yes     #    新 7 個が online なら、旧ランナーを空いたものから止め、全部止まったら MacBook の machine を orb stop（登録は残す）
bin/ci-mini retire-old --yes  # 9. 1 週間 CI が通ったら、旧ランナーを GitHub から削除し、MacBook の machine を orb delete
```

### ロールバック

- `retire-old` の前: `bin/ci-mini rollback` で MacBook の machine を起動します。旧ランナーの登録は残っているので、すぐ online に戻ります。
  新ランナーも止めるなら、Mac mini で先に watchdog を外します。外さないと、watchdog が 5 分以内に machine を起動し直します。

  ```bash
  launchctl bootout gui/$(id -u)/dev.pals.ci-watchdog
  orb stop pals-ci-1 pals-ci-2
  ```

  新ランナーに戻すときは `orb start pals-ci-1 pals-ci-2` を実行し、MacBook で `bin/ci-mini install-watchdog` を実行して watchdog を入れ直します。
- `retire-old` の後: 旧 machine は消えています。MacBook で `CI_MINI_HOST=local` と旧名の topology ファイルを使い、`create-machines` と `register` で作り直します。

### 登録の決まり（`--replace`）

`add-runner.sh` は冪等です。machine 内に同じ名前・同じ repo の登録があれば何もしません。違う登録があればエラーで止まります。
`ci-mini register` は GitHub 側の状態を見て決めます。

| GitHub の状態 | 動作 |
| --- | --- |
| 未登録 | 新しい token で登録する |
| offline | `--replace` で登録し直す（machine を作り直したとき） |
| online | token を渡さない。machine に登録が無ければエラー（別の場所で動いているランナーを奪わない） |

登録後に GitHub 上のラベルが `runners.conf` と一致するかも確かめます。ランナーの自動更新は有効のままです（GitHub が古い版を拒むため）。
token は `config.sh` に引数で数秒渡ります。`sudo` はコマンド行を journal に残すので、`runuser` で実行しています。

## 故障時の見方

```sh
bin/ci-mini status                         # GitHub の online/busy、machine、スロット、ディスクガード、docker の使用量
bin/ci-mini health                         # 各 machine の OK / WARN / FAIL
bin/ci-mini logs                           # watchdog のログ（Mac mini の ~/.local/state/pals-ci/watchdog.log）
bin/ci-mini logs pals-ci-1                 # machine 内の hook・cleanup・health の記録
bin/ci-mini logs pals-ci-1 actions.runner.AtsushiHosaka-pals-infra.pals-ci-infra-rel-mini.service
```

| 症状 | 見るところ |
| --- | --- |
| ジョブが queued のまま | `status` で該当ラベルのランナーが online か。ディスクガードが `pause` / `refuse` か。Mac mini がログイン前で止まっていないか |
| ジョブが「re-run this job」で失敗 | スロット待ちが 2 時間を超えた、またはディスクガードが `refuse` |
| ランナーが offline のまま | `health` の FAIL。登録拒否なら `register` で登録し直す |
| ジョブが時刻のエラーで即失敗 | `health` の clock。watchdog のログで時計を合わせた記録を見る |

## 試験

```sh
tests/selftest.sh     # この Mac で使い捨て machine pals-ci-selftest を作って通しで試し、最後に必ず消す
```

pals-infra に一意のラベル `pals-ci-selftest-<乱数>` でランナーを 1 個登録し、終わったら削除します。ほかの machine と `orb config` には触れません。

## 将来の拡張

- 別 repo の追加: `config/runners.conf` に行を足して `bin/ci-mini register <名前>`。
- `--ephemeral`（ジョブごとに使い捨て）: 掃除はさらに簡単になりますが、毎回の登録と tool cache の作り直しが要ります。
- macOS のジョブ: Tart で macOS VM を使う。M1 では同時 2 VM まで。
- 複数の Mac で pool: 同じラベルのランナーを別の Mac にも登録すれば、GitHub が空いている方へ割り振ります。
