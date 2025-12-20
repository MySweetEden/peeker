FROM python:3.13-slim

WORKDIR /app

# 依存関係のインストール用にuvを使用
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# 依存関係ファイルをコピー
COPY pyproject.toml .

# 依存関係をインストール
RUN uv sync --no-dev

# アプリケーションをコピー
COPY main.py .
COPY templates templates/

# ポート公開
EXPOSE 8000

# 起動コマンド
CMD ["uv", "run", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]


