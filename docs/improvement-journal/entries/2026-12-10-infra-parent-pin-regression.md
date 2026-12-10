# Mac mini CIで親の固定コミットの比較に失敗（2026-12-10）

Infra候補 `00beba4` では回帰ジョブ4件のうち3件が成功した。残る1件では、親リポジトリから取得するコミットを更新した際、検査の比較値だけが古いままで停止した。失敗したジョブは開始から8分42秒だった。

取得と実際のHEADの照合に同じ40桁の固定値を使うよう改める。台帳IDは `2026-12-10-seq43alpha-infra-parent-pin-regression`。[失敗したCI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48546066586/job/149150749394)
