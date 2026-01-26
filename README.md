# NoteAlchemist - 自律型Note編集部

Gemini 2.5 Flash駆動の自律型Note編集部。トレンド調査から記事構成案を作成し、執筆と画像編集（シーン変更）のための詳細な指示プロンプトを生成します。

## 機能

- **トレンド調査**: Brave Search APIを使用した最新トレンドの調査
- **記事構成作成**: 攻略ノウハウに基づいた売れる記事構成の生成（編集可能）
- **画像編集プロンプト生成**: 元画像のシーンを変更するための英語プロンプト生成
- **構成案編集**: 生成された構成案を編集してから記事を執筆可能
- **Markdown出力**: Noteに直接貼り付け可能なMarkdown形式での出力

## 技術スタック

- **バックエンド**: Python 3.14, Flask 3.1.2, Google Gen AI SDK
- **フロントエンド**: HTML5, CSS3, JavaScript (ES6+)
- **AI**: Gemini 2.5 Flash (Vertex AI)
- **認証**: Application Default Credentials (ADC) + サービスアカウント
- **デプロイ**: Google Cloud Run

## セットアップ

### 1. Brave Search APIキーの取得

1. [Brave Search API](https://brave.com/search/api/) のWebサイトにアクセス
2. アカウントを作成またはログイン
3. プランを選択（無料プランでも月間2,000クエリまで利用可能）
4. 管理画面の「API Keys」セクションに移動
5. 「Create API Key」または「Add API Key」をクリック
6. キー名を付けてキーを生成
7. 生成されたキーをコピー

**注意**: 無料プランでもクレジットカード登録が必要な場合があります（不正使用防止のため）

### 2. 環境変数の設定

`config/set_env.ps1` (Windows) または `config/set_env.sh` (Linux/Mac) を編集して、以下を設定してください：

- `PROJECT_ID`: GCPプロジェクトID
- `REGION`: GCPリージョン（デフォルト: us-central1）
- `BRAVE_API_KEY`: Brave Search APIキー（上記で取得したキー）

例：
```powershell
# Windows (set_env.ps1)
$env:PROJECT_ID = "your-gcp-project-id"
$env:BRAVE_API_KEY = "BSA_xxxxxxxxxxxxxxxxxxxxx"
```

### 2. 依存関係のインストール

```bash
cd backend
pip install -r requirements.txt
```

### 3. GCP認証設定

**ローカル開発**:
```bash
# サービスアカウントをimpersonateして認証（推奨）
gcloud auth application-default login \
    --impersonate-service-account=notealchemist@notealchemist-485203.iam.gserviceaccount.com \
    --project=notealchemist-485203
```

詳細は `docs/SERVICE_ACCOUNT_IMPERSONATION.md` を参照してください。

### 4. Vertex AI APIの有効化

```bash
gcloud services enable aiplatform.googleapis.com --project=notealchemist-485203
gcloud services enable generativelanguage.googleapis.com --project=notealchemist-485203
```

### 5. アプリケーションの起動

**Mac/Linux**:
```bash
source config/set_env.sh
./run.sh
```

**Windows**:
```powershell
.\config\set_env.ps1
.\run.bat
```

ブラウザで `http://localhost:8080` にアクセスしてください。

## プロジェクト構造

```
notearchemist/
├── docs/              # ドキュメント
├── moc/               # モック・プロトタイプ
├── backend/           # バックエンド実装
│   ├── app.py
│   ├── agents/
│   ├── utils/
│   └── prompts/
├── frontend/          # フロントエンド実装
│   ├── templates/
│   └── static/
└── config/            # 設定ファイル
```

## APIエンドポイント

- `POST /api/generate-structure`: 記事構成案を生成
- `POST /api/write-article`: 構成案を基に記事を執筆

詳細は `docs/IMPLEMENTATION.md` を参照してください。

## ライセンス

MIT License
