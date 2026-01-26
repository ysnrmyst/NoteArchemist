"""NoteAlchemist Flask Application"""

import os
import sys
import logging
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template, request, jsonify
from google import genai

from agents import TrendHunter, TheEditor
from utils import convert_to_markdown

# ログ設定
# ログファイルのパス
log_dir = Path(__file__).parent / "logs"
log_dir.mkdir(exist_ok=True)
log_file = log_dir / f"app_{datetime.now().strftime('%Y%m%d')}.log"

# ログ設定: ファイルとコンソールの両方に出力
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)
logger.info(f"ログファイル: {log_file}")

app = Flask(__name__, template_folder='../frontend/templates', static_folder='../frontend/static')

# Vertex AI クライアントの初期化
_project_id = os.environ.get("PROJECT_ID")
_region = os.environ.get("REGION", "us-central1")

if not _project_id:
    logger.warning("PROJECT_ID環境変数が設定されていません。")

_client = None
if _project_id:
    try:
        _client = genai.Client(
            vertexai=True,
            project=_project_id,
            location=_region
        )
        logger.info(f"Vertex AI クライアントを初期化しました: {_project_id}/{_region}")
    except Exception as e:
        logger.error(f"Vertex AI クライアントの初期化エラー: {e}")
        _client = None


def _extract_reply(response) -> str:
    """レスポンスからテキストを抽出"""
    if hasattr(response, 'text'):
        return response.text
    if hasattr(response, 'candidates') and response.candidates:
        texts = []
        for candidate in response.candidates:
            if hasattr(candidate, 'content'):
                if hasattr(candidate.content, 'parts'):
                    for part in candidate.content.parts:
                        if hasattr(part, 'text') and part.text:
                            texts.append(part.text)
                elif hasattr(candidate.content, 'text'):
                    texts.append(candidate.content.text)
        return ''.join(texts)
    return ""


@app.route("/")
def index():
    """メインページ"""
    return render_template("index.html")


@app.route("/healthz")
def healthz():
    """ヘルスチェック"""
    return jsonify({"status": "ok", "project_id": _project_id})


@app.post("/api/check-abstraction")
def check_abstraction():
    """テーマの抽象度を判定し、抽象的な場合は具体化候補を返す"""
    if not _client:
        return jsonify({"error": "Vertex AI クライアントが初期化されていません。PROJECT_ID環境変数を設定してください。"}), 500
    
    try:
        data = request.get_json()
        theme = data.get("theme")
        
        if not theme:
            return jsonify({"error": "theme is required"}), 400
        
        logger.info(f"抽象度判定開始: {theme}")
        
        # TrendHunterで抽象度判定
        brave_api_key = os.environ.get("BRAVE_API_KEY")
        trend_hunter = TrendHunter(_client, brave_api_key)
        is_abstract, direction_candidates = trend_hunter.check_abstraction(theme)
        
        return jsonify({
            "is_abstract": is_abstract,
            "direction_candidates": direction_candidates if is_abstract else []
        })
        
    except Exception as e:
        logger.exception("Abstraction check error")
        return jsonify({"error": str(e)}), 500


@app.post("/api/generate-structure")
def generate_structure():
    """記事構成案生成のメインエンドポイント"""
    if not _client:
        return jsonify({"error": "Vertex AI クライアントが初期化されていません。PROJECT_ID環境変数を設定してください。"}), 500
    
    try:
        data = request.get_json()
        theme = data.get("theme")
        direction = data.get("direction")  # Phase 1: 方向性選択（Phase 2で活用予定）
        
        if not theme:
            return jsonify({"error": "theme is required"}), 400
        
        logger.info(f"構成案生成開始: {theme}" + (f" (方向性: {direction})" if direction else ""))
        
        # Agent A: TrendHunter
        brave_api_key = os.environ.get("BRAVE_API_KEY")
        trend_hunter = TrendHunter(_client, brave_api_key)
        # 方向性が選択されている場合は、それを検索キーワード生成に反映
        trend_report, search_results_raw = trend_hunter.generate_report(theme, direction=direction)
        
        logger.info("TrendHunter完了")
        
        # Agent B: TheEditor
        editor = TheEditor(_client)
        try:
            strategy = editor.load_strategy()
            logger.info("攻略プロンプト読み込み成功")
        except Exception as e:
            logger.error(f"攻略プロンプト読み込みエラー: {e}")
            return jsonify({
                "error": f"攻略プロンプトファイルの読み込みに失敗しました: {str(e)}",
                "detail": "backend/prompts/X_Note_Strategy.txt が存在するか確認してください。"
            }), 500
        
        try:
            structure_data = editor.finalize_structure_json(trend_report, strategy, search_results_raw=search_results_raw, theme=theme)
            logger.info("TheEditor完了")
        except Exception as e:
            logger.exception(f"TheEditor処理エラー: {e}")
            return jsonify({
                "error": f"構成案の生成に失敗しました: {str(e)}",
                "detail": "Vertex AI APIの権限設定を確認してください。"
            }), 500
        
        return jsonify({
            "structure": structure_data,
            "trend_report": trend_report,
            "search_results_raw": search_results_raw
        })
        
    except Exception as e:
        logger.exception("Structure generation error")
        return jsonify({"error": str(e)}), 500


@app.post("/api/write-article")
def write_article():
    """構成案を基にGeminiで記事を執筆するエンドポイント"""
    if not _client:
        return jsonify({"error": "Vertex AI クライアントが初期化されていません。"}), 500
    
    try:
        data = request.get_json()
        production_instructions = data.get("production_instructions")
        structure = data.get("structure")
        
        if not production_instructions:
            return jsonify({"error": "production_instructions is required"}), 400
        
        writing_prompt = production_instructions.get("writing_prompt")
        if not writing_prompt:
            return jsonify({"error": "writing_prompt is required"}), 400
        
        logger.info("記事執筆開始")
        
        # Geminiで記事本文を生成
        response = _client.models.generate_content(
            model="gemini-2.5-flash",
            contents=writing_prompt
        )
        
        article_text = _extract_reply(response)
        
        logger.info("記事執筆完了")
        
        # Markdown形式に変換
        markdown = convert_to_markdown(
            article_text=article_text,
            structure=structure
        )
        
        return jsonify({
            "markdown": markdown,
            "article_text": article_text,
            "structure": structure,
            "scene_prompt": production_instructions.get("scene_prompt")
        })
        
    except Exception as e:
        logger.exception("Article writing error")
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
