"""Markdown変換ユーティリティ"""

from typing import Dict, Any
from datetime import datetime


def convert_to_markdown(
    article_text: str,
    structure: Dict[str, Any],
    image_url: str = None
) -> str:
    """
    記事をNote用Markdown形式に変換
    
    Args:
        article_text: 記事本文（Markdown形式）
        structure: 構成案データ
        image_url: 画像URL（オプション）
        
    Returns:
        Markdown形式の記事
    """
    title = structure.get('selected_title', structure.get('title', '記事タイトル'))
    
    markdown = f"# {title}\n\n"
    
    if image_url:
        markdown += f"![アイキャッチ画像]({image_url})\n\n"
    
    markdown += f"**作成日**: {datetime.now().strftime('%Y年%m月%d日')}\n\n"
    markdown += "---\n\n"
    
    # 記事本文をそのまま追加（GeminiがMarkdown形式で出力する前提）
    markdown += article_text
    
    return markdown
