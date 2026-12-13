# SWIFT-DRAG v1.3 / 3D Globe 追加パッチ

対象: v1.2 F107 Integration を導入済みの SWIFT-DRAG。ZIP を解凍して同じパスへ追加・上書きしてください。`docs/index.html` は v1.2 の版にリンクを1行追加したものです。独自編集がある場合は上書きせず `<a href="./globe.html">SWIFT-DRAG 3D</a>` をヘッダーに追加してください。その他は新規ファイルです。Workflow・Python・履歴ブランチ・F107・TEC/ION 連接は変更しません。

1. docs/globe.html, docs/globe.mjs, docs/globe-core.mjs を追加
2. docs/index.html にリンクを追加（または上書き）
3. tests/test_globe.mjs と README_3D.md を任意で追加
4. 既存 Actions で再公開。GitHub Pages の `/globe.html` またはメインページのリンクを開く。

データ: 既存の docs/forecast.json（schema swift-drag-v1）と docs/density.json を読み込みます。発表時刻が一致しない場合、密度表示を停止します。予報は 24/48/72h 累積、密度は発表後0–72hを3h刻み。欠測は補完しません。ランキングは物理モデルの値を使用し、経験補正/AIを混同しません。F10.7、F10.7a、Kp は既存予報フレームを表示。

軌道線は高度と傾斜角で定義した架空の代表円軌道の模式図（軌道面は固定配置）。局所色は同一時刻の密度格子を双線形補間して評価。個別の実衛星やデブリの位置、精密な軌道伝搬、軌道決定ではありません。高度倍率は表示だけに影響します。累積低下量は時刻スライダーと独立した予報期間の値です。赤は大きい値、紫は静穏時との差が負、灰は欠測。高度シェルは既存格子の色分けであり、実際の大気の境界ではありません。

背景は CesiumJS 1.133.0 (jsDelivr) + Esri World Imagery (ArcGIS REST)。出典は Cesium のクレジットに表示。サービス利用条件を確認し、組織で使用する際は許可されたタイルサービスに置換してください。Leafletの既存タイル設定は未確認のため、一般的な衛星画像ベースマップを採用しています。外部ネットワーク/WebGL が制限される環境では地図が表示できない場合があります。3D 初期化に失敗してもランキング等は使用可能。衛星画像取得失敗時は基底色を表示。

テスト: `node --test tests/test_globe.mjs` (Node 22)。ブラウザ/WebGL、CDN・衛星画像の実通信、GitHub Pages 実環境は未検証。
