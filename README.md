# Peeker

アクセス情報＆画像メタデータ表示アプリです。

## 機能

- **リクエスト情報表示**: アクセス元のIP、User-Agent、推定位置情報などを表示
- **画像アップロード**: Google Photoライクな＋ボタンでファイル選択/カメラ撮影
- **画像プレビュー**: アップロードされた画像をプレビュー表示
- **EXIF情報表示**: 画像に含まれるメタデータをすべて表示
- **撮影位置の地図表示**: GPS情報がある場合、地図上にピンを表示

## 対応フォーマット

- JPEG, PNG, HEIC など画像全般
- Android/iPhoneで撮影した写真に対応

## 技術スタック

- FastAPI
- htmx
- Tailwind CSS
- Pillow (EXIF抽出)
- pillow-heif (HEIC対応)
- Leaflet.js (地図表示)

## 起動方法

### 1. 依存関係のインストール

```bash
uv sync
```

### 2. サーバーの起動

```bash
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

または

```bash
uv run python main.py
```

### 3. ブラウザでアクセス

- ローカル: http://localhost:8000
- スマホからアクセスする場合: `http://<PCのIPアドレス>:8000`

## 注意事項

- **データは一切保存されません** - 画像・メタデータは一時的にサーバ側で処理するのみ
- 認証機能はありません
- Androidブラウザからの画像アップロードではGPS情報が削除される場合があります
