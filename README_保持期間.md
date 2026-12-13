# SWIFT-DRAG v1.4 デブリ履歴・保存期間パッチ

v1.2（F107）とv1.3（3D）を前提とした差分。ZIP内のファイルをリポジトリの同じパスへ上書き・追加。既存の .github/workflows/pages.yml と swift-drag-history ブランチは削除しない。Actions > Build and publish SWIFT-DRAG > Run workflow で実行。

## 取得
- DEBRIS_GROUPS が空なら、CelesTrak GP CSVの既存3デブリ群（FENGYUN 1C、IRIDIUM 33、COSMOS 2251）を既定で利用。既存変数の設定があればその値を優先。`off` で停止できる。
- 既存の3時間周期、gzip、HTTPエラー時の停止を維持。原因を確認した後にだけ reset_fetch_block を使用。利用条件 https://celestrak.org/usage-policy.php を遵守する。GitHubからの実取得は未検証。
- 既存の固定サンプル（各高度・傾斜角群最大8個、最大320個）、選別条件を維持する。初期3群は全軌道を代表しない。現行のGP CSVはTLE相当の軌道情報だが、保存は検証に必要な平均要素由来の値・ハッシュ化ID・Epoch等のみ。生TLEや全GP CSVを保存するわけではない。

## 保存期間（UTC）
- `_history/debris.json.gz`: GP由来の必要な軌道情報をEpochから30日保持。ID×Epochで重複排除。
- `_history/daily_loss.json.gz`: 日別・軌道群別の24時間換算の符号付き軌道長半径低下量中央値、個体数を365暦日保持。前後のUTC 00時に近い独立Epoch（±6h、区間19.2–28.8h）、既存の異常変化除外を利用。最低5個体。観測Kpや予報の有無に依存しない。欠測日は無補間。個体ごとの精密な高度観測ではない。
- `_history/matches.json.gz`: 予報照合結果を対象時刻から365日保持。既存記録を優先し、重複を除外。軌道要素が消えても学習・評価履歴を維持。
- `_history/issues.json.gz`: 従来の群別発表履歴365日を維持。
- 初回更新では旧履歴から低下量と照合記録を抽出してから30日超の要素を除外する。既に存在しない観測は復元できない。
- `docs/daily-loss.json`: 5個体以上の群の集計のみを公開。トップページに日別表とCSVを追加。F107・3D・連接へのリンクを維持。

保持期間は現行履歴ファイルへの適用であり、Gitの過去コミットからの消去ではない。公開リポジトリに保存する情報が公開可能か確認すること。厳密な消去が必要な場合は履歴の保存先を別のストレージにする。

合成データによるPython 28件、3D JavaScript 8件を検証。GitHub Actionsでの実データ取得と公開は未確認。
