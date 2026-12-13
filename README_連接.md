# SWIFT-DRAG v1.1 連接パッチ

既存の SWIFT-DRAG v1.0 に対して適用する差分です。SWIFT-TEC・SWIFT-ION・旧 space-weather-drag のリポジトリには変更を加えません。中性大気密度モデル・デブリ検証・履歴ブランチも変更しません。

## 適用方法

1. ZIPを解凍し、SWIFT-DRAGのルートへ `docs/`、`scripts/`、`tests/` を配置（`docs/index.html` は上書き）。
2. `.github/workflows/pages.yml` を最後に上書き。GitHub上の既存ファイルを独自変更している場合は差分を確認し、Build read-only SWIFT integration dashboard のステップだけ追記。
3. Actions > Build and publish SWIFT-DRAG > Run workflow。Pages設定済みであること。
4. DRAGトップの「SWIFTシリーズ統合ダッシュボード」を開く。

## 連接するデータ

- TEC: `https://sgsy4c2zh7-tech.github.io/tec_tool_globalgrid_f107_copy/data/ai/kp_forecast_archive.json` の実予報アーカイブ。cold-start疑似予報・観測値・estimatedを除外。3時間区間の値を表示。
- ION: `https://sgsy4c2zh7-tech.github.io/SWIFT-ION/i_scale.json` の発表時点以後のfoF2とI-scale。4観測所、30分値。暫定係数と供給係数の出典を表示。
- DRAG: 同一実行の `forecast.json` からKp・F10.7。共通UTCグリッドの±15分以内の対応フレームを採用し、元時刻を表示。補間はしません。密度地図は既存DRAG画面へのリンク。
- 外部ソースは24時間以内の発表のみ採用し、異なる発表時刻は別表示。取得失敗・欠測は空欄で表示し、DRAGの公開処理を続行します。

公開URLは既存コードの出力パス・既知のリポジトリ名から組み立てた初期値で、実際の公開先や到達性は未確認です。カスタム公開先の場合は Settings > Secrets and variables > Actions > Variables に `SWIFT_TEC_KP_URL` / `SWIFT_ION_ISCALE_URL` を設定してください（公開・再配布許可済みHTTPSデータのみ。認証情報・機密URLを入れないこと）。ナビゲーションのURLは `docs/integration.html` のリンクを適宜変更します。

新規生成ファイル: `docs/integration.json`。既存の履歴や原データはコピーせず、共通時刻に対応する必要な予報値だけを公開します。外部データを自サイトで表示してよいことを確認してください。

## 検証範囲

既存9件・追加4件の単体テスト、JS構文、YAML構文をローカルで確認。GitHub本体への反映・ライブAPIの到達性・Pages公開・実NRLMSISは未確認。TEC/foF2による密度補正やモデル入力の置換は行っていません。研究用途のみ。
