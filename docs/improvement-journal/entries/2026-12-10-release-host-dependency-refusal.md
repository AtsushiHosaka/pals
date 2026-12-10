# ホストに必要な依存ファイルが不足（2026-12-10）

Infraの候補 `e5109f8` をMac miniで再試験し、転送は両ホストで通った。computeは2試行とも成功。controlは2試行とも、稼働確認と復旧のホスト用ファイルが足りずに所有状態の確認で停止した。

ホストが参照する全ファイルについて、転送物が指定のハッシュと一致するテストを加える。関連台帳は `2026-12-10-seq43alpha-host-dependency-refusal`。[ホスト試験ログ](https://github.com/AtsushiHosaka/pals-infra/actions/runs/48538000949/job/149122664378)
