#!/bin/bash

echo "========================================"
echo "NoteAlchemist アプリケーション起動"
echo "========================================"
echo ""

# 環境変数を読み込む
echo "環境変数を読み込んでいます..."
source config/set_env.sh
if [ $? -ne 0 ]; then
    echo "エラー: 環境変数の読み込みに失敗しました"
    echo "config/set_env.sh を確認してください"
    exit 1
fi

# 環境変数が設定されているか確認
if [ -z "$PROJECT_ID" ]; then
    echo "エラー: PROJECT_IDが設定されていません"
    echo "config/set_env.sh を確認してください"
    exit 1
fi

echo "環境変数設定完了:"
echo "  PROJECT_ID=$PROJECT_ID"
echo "  REGION=$REGION"
echo "  BRAVE_API_KEY=***（設定済み）"
echo ""

# プロジェクトディレクトリに移動
cd backend || exit 1

# Pythonがインストールされているか確認
if ! command -v python3 &> /dev/null; then
    echo "エラー: Pythonがインストールされていません"
    echo "Python 3.11以上をインストールしてください"
    exit 1
fi

# 仮想環境が存在するか確認
if [ -f "../venv/bin/activate" ]; then
    echo "仮想環境をアクティベートしています..."
    source ../venv/bin/activate
else
    echo "警告: 仮想環境が見つかりません"
    echo "グローバル環境を使用します"
fi

# 依存関係がインストールされているか確認
if [ ! -f "requirements.txt" ]; then
    echo "エラー: requirements.txtが見つかりません"
    exit 1
fi

echo ""
echo "========================================"
echo "Flaskアプリケーションを起動しています..."
echo "URL: http://localhost:8080"
echo "========================================"
echo ""
echo "停止するには Ctrl+C を押してください"
echo ""

# Flaskアプリケーションを起動
python3 app.py

# エラーが発生した場合
if [ $? -ne 0 ]; then
    echo ""
    echo "エラー: アプリケーションの起動に失敗しました"
    exit 1
fi
