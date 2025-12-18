# Image EXIF Viewer

シンプルな画像ビューア＆EXIF情報表示アプリです。

## 機能

- **リクエスト情報表示**: アクセス時のリクエスト情報を表示
- **画像アップロード**: Google Photoライクな＋ボタンでファイル選択/カメラ撮影
- **画像プレビュー**: アップロードされた画像をプレビュー表示
- **EXIF情報表示**: 画像に含まれるEXIF情報をすべて表示

## 対応フォーマット

- JPEG, PNG, HEIC など画像全般
- Android/iPhoneで撮影した写真に対応

## 技術スタック

- FastAPI
- htmx
- Tailwind CSS
- Pillow (EXIF抽出)
- pillow-heif (HEIC対応)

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

- **データは一切保存されません** - 画像・EXIF情報は一時的にサーバ側で処理するのみ
- 認証機能はありません

