# SWIFT-DRAG v1.2 / SWIFT-F107

## 更新方法
このZIPは v1 の研究版に対する累積パッチです。v1.1連接の7ファイルを含むため、v1.1をまだ適用していなくても構いません。ZIPを展開し、同じディレクトリ構造でファイルを新規作成または上書きしてください。GitHub Actionsが公開元の場合、最後に `.github/workflows/pages.yml` を反映して実行。既存の `swift-drag-history` ブランチを削除しないでください。

- `docs/index.html` と `docs/integration.html` から `f107.html` に移動できます。
- `docs/f107.json` は3時間ごとの既存ワークフローの `scripts/run.py` により生成。JSONは他のシステムから参照可能ですが、TEC/ION側のコードは未変更です。
- NOAA 45日予報は発表日込みで最大45日。最新発表が前日なら表示件数が減ることがあります。予報の古さ・欠損は推測で埋めません。
- `history/f107_issues.json.gz` は既存の履歴ブランチに保存。UTC日付ごとに最初に取得した将来日予報を固定し、365日保存します。同日の画面更新値は変わることがあります。
- SWIFT補正は予報日ごとのNOAA残差の中央値（±25 sfu制限）。最近90件まで、20件以上で過去70%の学習と新しい30%の保留検証を行い、MAE改善が0.1 sfu超の場合のみ適用します。深層学習ではありません。実際に過去に発表した補正値をNOAA値と同じ組で評価します。保留検証の改善は将来の精度を保証しません。
- 27日前の実測は参考表示のみ（未観測日なら空白）。
- NRLMSISは対象日の前日F10.7と対象日中心81日平均（±40日）を使用。取得済み実測を優先し、未来はSWIFT補正済み値（未学習時NOAA）を使用。81日中60日以上かつ実測/予報がそれぞれ25日以上なら中心平均の近似、全81日なら完全な日数の中心平均。条件不足時は旧来の後方平均に戻し、モードを記録します。中心平均の将来部分は予報なので最終確定値ではありません。
- Kp/Apの取得・変換、デブリ履歴、既存モデルの検証、公開用データ構造の基本仕様は維持。
- 初回は検証件数0。過去に取得していない発表を捏造しません。

## 確認
`python -m unittest discover -s tests -v` (19件)、`node --check docs/f107.mjs` 成功。ローカルのテストは合成入力で実施。GitHubの実運用、ブラウザ表示、pymsis本体による全計算は未確認。取得できない場合は Actions のログと `f107.json` の status を確認してください。

NOAA: https://services.swpc.noaa.gov/json/45-day-forecast.json
pymsis: https://swxtrec.github.io/pymsis/reference/generated/pymsis.msis.calculate.html
