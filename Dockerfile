FROM python:3.14-slim

WORKDIR /app

# 依存関係のインストール
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# アプリケーションコードとプロンプトファイルをコピー
COPY backend/app.py .
COPY backend/agents/ agents/
COPY backend/utils/ utils/
# プロンプトファイルをコピー（.gitignoreで除外されているため、明示的にコピー）
COPY backend/prompts/X_Note_Strategy.txt prompts/X_Note_Strategy.txt

# フロントエンドファイルをコピー
# Flaskアプリはtemplate_folder='../frontend/templates'を使用しているため、
# /app/../frontend/ = /frontend/ にコピーする
COPY frontend/ /frontend/

EXPOSE 8080

# Cloud RunではPORT環境変数を使用する
ENV PORT=8080

# PORT環境変数を読み取るためのENTRYPOINTスクリプト
RUN echo '#!/bin/sh\nexec gunicorn --bind "0.0.0.0:${PORT:-8080}" --workers 1 --threads 8 --timeout 0 app:app' > /entrypoint.sh && \
    chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
