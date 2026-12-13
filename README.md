# SWIFT-DRAG v2.0

**更新手順と現行仕様は [README_v2.0.md](README_v2.0.md) を最優先してください。** 以下は初期版の設計資料（旧仕様を含む）です。

# SWIFT-DRAG — 熱圏大気ドラッグ環境の研究用予報 v1.0

## インストール（GitHub Pages）

1. 新規 GitHub リポジトリ `SWIFT-DRAG` を作成。既存の SWIFT-TEC、SWIFT-ION、space-weather-drag は変更しません。データ利用条件に応じて非公開リポジトリを選び、Pages 公開可否を確認してください。
2. ZIPを解凍し、**中身**（`scripts/`, `docs/`, `tests/`, `data/`, `requirements.txt`, `.gitignore`, `README.md`, `.github/`）をリポジトリのルートへアップロード。`.github/workflows/pages.yml` は最後。隠しフォルダ `.github` が表示されない場合は GitHub の Add file > Create new file で `.github/workflows/pages.yml` を作成して内容を貼り付ける。
3. Settings > Pages > Build and deployment > Source: GitHub Actions。Settings > Actions > General でワークフローの権限を確認（履歴ブランチへの書き込みが必要）。
4. デブリ自動取得を有効にする場合、CelesTrak 利用条件を確認し、Settings > Secrets and variables > Actions > Variables に `DEBRIS_GROUPS` を設定。初期候補は `fengyun-1c-debris,iridium-33-debris,cosmos-2251-debris`（グループURLのライブ疎通は未検証）。配布元のデータをGitHub履歴に保存・公開してよいか事前に確認。自動取得を使わない場合、変数は不要。
5. Actions > Build and publish SWIFT-DRAG > Run workflow。初回から気象入力がそろえば密度予報が生成されます。デブリ検証・学習はデータ蓄積後。Pagesの画面で取得状況を確認。

**自動取得に失敗するとロックされます。** 原因・配布元の利用条件を調査した後だけ Run workflow の reset_fetch_block を選択。手動実行でも取得間隔は最短3時間。自動取得の初期値は無効です。

## ローカルで動作させる

Python 3.11 推奨。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/run.py --history history --docs docs
python -m http.server 8000 --directory docs
```

ブラウザ `http://localhost:8000`。デブリ CSV は `data/input/` に保存（列名は `debris.template.csv`）。提供元の正式な debris 分類を含む OMM/GP CSV を使用してください。単独取得ファイルは公開しないでください。CSVの Git 登録は既定で除外しています。GitHub上で直接アップロードすると `.gitignore` は適用されないので注意。

## 計算仕様

- NRLMSIS 2.1 (`pymsis`): 高度200〜1000km（50km）、緯度10°・経度15°、時間30分、72h。公開密度地図は3h間隔（軽量化）。
- NOAA Kp 3h予報、観測Kp履歴、日別Ap/F10.7予報。Kpを標準ap表へ変換、7要素の磁気活動履歴を用いる。欠測した未来3h値は日別Apを利用する場合があり、品質ラベルに記録。過去の不足を未来の予報で置き換えない。F10.7平均は発表時点の過去81日から作る近似（最低20日、60日未満は短期平均として明示）。公式MSISの中心化81日平均とは異なる。
- 静穏シナリオは同一F10.7・ap=4。代表円軌道（0,30,51.6,70,90,98,110°）の緯度滞在分布と全経度平均を利用。`CdA/m=0.02 m²/kg` を仮定し、固定高度で `da/dt=-rho*(CdA/m)*sqrt(mu*a)` を積分。大気共回転・風・軌道低下のフィードバック、楕円軌道、LTANごとの影響は未実装。
- 実績の代理指標はGP平均運動からケプラー式で計算した軌道長半径。SGP4の平均要素補正をしていないため精密観測ではありません。高度・傾斜角別に最大8個体、固定コホート（最大320個体）。離心率0.02超・明らかな軌道要素の変化を除く。初期の3グループだけでは高度・傾斜角全体を代表しません。個体数が不足する層は追加の許諾済みCSVで補完。
- 予報発表時点に入手済みのEpochだけを初期値にし、後日入手した独立のGPで検証。時刻差最大±6h、実際の区間長で近似補正、差が大きい区間を除外。観測Kpが完備した期間のみ。24/48/72h、365日、MAE/RMSE/Bias/的中率。的中は `abs(error)<=max(100m, 0.3*abs(observed))`（暫定評価閾値）。個体の真のCdA/mが不明のため、群予報と個体のGP変化を比較した研究的整合性評価です。
- 経験補正は静穏時の群別実績/物理比の中央値、最低20照合・5個体。AIは過去の物理予報・静穏予報・高度・傾斜角・予報期間を使う勾配ブースティング。時系列・個体分離の保留データで経験予報よりMAEが5%以上改善した場合のみ採用。未学習モデルの検証値は空欄。経験補正・AIは群の実効的な補正であり密度そのものの独立検証ではない。
- 履歴は専用 `swift-drag-history` ブランチ。生のカタログIDやTLEを公開Pagesへ出さず、ハッシュ化IDと必要な平均要素を保存。ハッシュは匿名性を保証しない。365日超のレコードは現行ファイルから除外するが Git の過去コミットには残る。厳密な消去が必要な場合は別の私有ストレージを利用する。
- 既存SWIFT-TEC/IONとのデータ統合は今後。現版は共通のNOAAデータを独立取得。TEC/foF2を密度に直接変換していない。Swarm等の独立密度観測、Space-Track履歴自動バックフィル、LTAN・楕円軌道・精密軌道伝搬、学習済みモデルの運用検証は未実装。

## データ出典

- NOAA SWPC: https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json 、 https://services.swpc.noaa.gov/json/45-day-forecast.json 、 https://services.swpc.noaa.gov/json/f107_cm_flux.json
- NRLMSIS / pymsis: https://swxtrec.github.io/pymsis/reference/generated/pymsis.msis.calculate.html
- CelesTrak GP / OMM: https://celestrak.org/NORAD/documentation/gp-data-formats.php 、 https://celestrak.org/usage-policy.php

## 検証と制限

合成入力を用いた単体テスト、JavaScript構文、YAML構文は確認済み。開発環境にはpymsisがなく、実NRLMSIS実行・実際のデータ取得・GitHub Actions/Pages公開は未検証。モデル誤差・データ不足・観測誤差を考慮して研究用途にのみ使用してください。
