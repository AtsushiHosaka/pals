# 署名アダプターの比較対象不足でMac mini CIが停止（2026-12-10）

Infra候補 `8e8dd8e` の回帰ジョブ4件のうち3件が通過した。署名ゲートの回帰では、コードのハッシュに新しく含めたアダプターが、検査側で比較するファイル一覧に入っていなかった。失敗した回帰ジョブは152秒で停止した。比較対象を修正後、ローカルの署名ゲート回帰15件が成功した。

台帳IDは `2026-12-10-seq43alpha-infra-signer-fingerprint-regression`。[失敗したMac mini CI](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48550707077/job/149166777920)
