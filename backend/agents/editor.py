"""Agent B: TheEditor - 編集長兼アートディレクター"""

import os
import json
import logging
from typing import Dict, Any, List
from pathlib import Path
from google import genai

logger = logging.getLogger(__name__)


class TheEditor:
    """攻略ノウハウに基づき、売れる記事構成案を作成し、執筆と画像編集のプロンプトを生成"""
    
    def __init__(self, client: genai.Client, strategy_file_path: str = None):
        """
        Args:
            client: Vertex AI クライアント
            strategy_file_path: 攻略プロンプトファイルのパス（デフォルト: backend/prompts/X_Note_Strategy.txt）
        """
        self.client = client
        self.model_name = "gemini-2.5-flash"
        
        # デフォルトパス: backend/prompts/X_Note_Strategy.txt
        if strategy_file_path is None:
            base_dir = Path(__file__).parent.parent
            strategy_file_path = base_dir / "prompts" / "X_Note_Strategy.txt"
        self.strategy_path = Path(strategy_file_path)
    
    def load_strategy(self) -> str:
        """攻略プロンプトを読み込む"""
        try:
            with open(self.strategy_path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            error_msg = (
                f"攻略プロンプトファイルが見つかりません: {self.strategy_path}\n"
                "backend/prompts/X_Note_Strategy.txt に配置してください。"
            )
            logger.error(error_msg)
            raise FileNotFoundError(error_msg)
        except Exception as e:
            logger.error(f"攻略プロンプトファイルの読み込みエラー: {e}")
            raise
    
    def generate_title_options(self, trend_report: str, strategy: str) -> List[str]:
        """
        タイトル案を3つ生成（権威性・期間リターン・一般論破壊を含む）
        
        Args:
            trend_report: トレンド調査レポート
            strategy: 攻略ノウハウ
            
        Returns:
            タイトル案のリスト（3つ）
        """
        prompt = f"""
{strategy}

上記の攻略ノウハウに基づき、以下のトレンド調査結果から、
「権威性」「期間リターン」「一般論破壊」の要素を含むタイトル案を3つ作成してください。

トレンド調査結果:
{trend_report}

タイトル案（3つ、番号付きで出力）:
"""
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            
            text = self._extract_text(response)
            
            # タイトル案を抽出（1. 2. 3. で始まる行を探す）
            titles = []
            for line in text.split('\n'):
                line = line.strip()
                if line and (line.startswith('1.') or line.startswith('2.') or line.startswith('3.')):
                    # 番号と引用符を除去
                    title = line.split('.', 1)[1].strip()
                    title = title.strip('「」"\'')
                    if title:
                        titles.append(title)
            
            # 3つない場合は補完
            while len(titles) < 3:
                titles.append(f"タイトル案{len(titles) + 1}")
            
            return titles[:3]
            
        except Exception as e:
            logger.error(f"タイトル生成エラー: {e}")
            return [
                "タイトル案1",
                "タイトル案2",
                "タイトル案3"
            ]
    
    def generate_structure(self, trend_report: str, strategy: str) -> str:
        """
        記事構成案を生成（無料/有料部分を分ける）
        
        Args:
            trend_report: トレンド調査レポート
            strategy: 攻略ノウハウ
            
        Returns:
            記事構成案（文字列）
        """
        prompt = f"""
{strategy}

上記の攻略ノウハウと以下のトレンド調査結果に基づき、
「無料部分（セールス）」と「有料部分（価値提供）」を分けた詳細な記事構成案を作成してください。

トレンド調査結果:
{trend_report}

記事構成案（見出しと要点を含む）:
"""
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            
            return self._extract_text(response)
            
        except Exception as e:
            logger.error(f"構成案生成エラー: {e}")
            return "記事構成案の生成に失敗しました。"
    
    def generate_scene_prompt(self, theme: str, trend_report: str) -> str:
        """
        画像編集用のシーン変更プロンプトを生成
        
        Args:
            theme: 記事テーマ
            trend_report: トレンド調査レポート
            
        Returns:
            シーン変更用の英語プロンプト
        """
        prompt = f"""
記事のテーマ: {theme}

トレンド調査結果:
{trend_report}

上記のテーマに基づいて、元画像のキャラクターのシーンを変更するための英語プロンプトを作成してください。

【画像編集プロンプト作成ガイドライン】
- 元画像には「メインキャラクター（私）」が描かれています
- キャラクターの外見（Style）を維持したまま、記事テーマに合ったアクションや小道具を持たせる
- 必須フォーマット: "Change the scene so that the character is [Action/Pose] with [Props/Objects]. The context is [Situation]. Keep the character's original design and the anime graphic recording style."

例:
- Theme: "毎日のトレンド調査が大変"（課題提起）
  -> "Change the scene so that the character is looking exhausted, buried under a pile of flying documents and graphs. The context is information overload. Keep the character's original design and the anime graphic recording style."
- Theme: "AIで自動化に成功"（解決策）
  -> "Change the scene so that the character is relaxing with a cup of coffee while a glowing robot works on a laptop in the background. The context is automated workflow efficiency. Keep the character's original design and the anime graphic recording style."
- Theme: "Vibe Codingの実践"（技術解説）
  -> "Change the scene so that the character is pointing confidently at a floating holographic code window. The context is explaining a technical concept simply. Keep the character's original design and the anime graphic recording style."

シーン変更プロンプト（英語のみ、上記のフォーマットに従う）:
"""
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            
            text = self._extract_text(response)
            
            # プロンプトのみを抽出（引用符や説明文を除去）
            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                if line.startswith('Change the scene'):
                    return line.strip('"\'')
            
            # 見つからない場合はそのまま返す
            return text.strip()
            
        except Exception as e:
            logger.error(f"シーンプロンプト生成エラー: {e}")
            return "Change the scene so that the character is working on a laptop with code displayed. The context is technical work. Keep the character's original design and the anime graphic recording style."
    
    def create_writing_prompt(
        self, 
        title: str, 
        structure: str,
        strategy: str,
        trend_report: str = None,
        search_results_raw: str = None,
        theme: str = None
    ) -> str:
        """
        Geminiで記事を執筆するための詳細プロンプトを作成
        
        Args:
            title: 選択されたタイトル
            structure: 記事構成案
            strategy: 攻略ノウハウ
            trend_report: トレンド調査レポート（固有名詞を含む）
            search_results_raw: 検索結果の生データ（店名、URL、住所などの具体的な情報を含む）
            theme: 記事テーマ（地域名や条件を含む）
            
        Returns:
            執筆プロンプト
        """
        trend_section = ""
        if trend_report:
            trend_section = f"""
# トレンド調査結果（参考情報）
{trend_report}
"""
        
        search_results_section = ""
        theme_filter = ""
        if theme:
            theme_filter = f"""
【最重要】記事テーマ: {theme}
- **テーマに合致する情報のみを使用してください**。テーマに含まれる地域名（例：「知多市」）や条件（例：「アラフィフ」）に合致しない検索結果の情報は、記事に含めないでください。
- 検索結果にテーマに合致する情報が含まれていない場合は、その旨を記事内で明確に記載してください（例：「検索結果には、テーマ「{theme}」に直接関連する情報は含まれていませんでした」）。
- テーマに合致しない地域や条件の情報を記事に含めないでください。
"""
        
        if search_results_raw:
            search_results_section = f"""
# 検索結果の生データ（必ず参照してください）
{search_results_raw}
{theme_filter}
【最重要】検索結果にテーマに合致する具体的な情報（店名、観光地名、イベント名、商品名など）が見つからない場合の対応：
- **検索結果にテーマに合致する具体的な固有名詞（店名、観光地名、イベント名、商品名、URLなど）が見つからない場合は、それらを紹介する記事を作成しないでください。**
- 代わりに、「検索結果には、テーマ「{theme}」に直接関連する具体的な情報は見つかりませんでした」という旨を記事内で明確に記載してください。
- 検索結果に存在しない固有名詞（店名、観光地名、イベント名、商品名、URLなど）を創作したり、example1のような仮の情報を使用したりしないでください。
- 架空の情報を紹介するような内容は絶対に書かないでください。

【最重要】検索結果にテーマに合致する具体的な情報が見つかった場合：
- **検索結果に含まれる固有名詞（商品名、作品名、店名、観光地名、イベント名、企業名、URL、住所、電話番号など）は、必ずそのまま正確に記事に記載してください。**
- **固有名詞をマスク（▫️▫️など）したり、省略したりしないでください。**
- **検索結果に存在する固有名詞は、そのまま正確に記載することが必須です。**
- テーマに合致する情報のみを記載してください。
- 検索結果に含まれる実際の固有名詞や連絡先情報のうち、テーマに合致するもののみを使用してください。
"""
        
        prompt = f"""
以下の構成案に基づいて、Note用の記事を執筆してください。

# タイトル
{title}

# 執筆スタイル
- 一人称は「私」を使用
- 課題解決型ロジックで構成
- 読者との距離感を縮める
- 実体験に基づく内容を強調

# 記事構成
{structure}

# 攻略ノウハウ
{strategy}
{trend_section}
{search_results_section}
# 重要な注意事項
- **固有名詞の扱い（必須）**: 検索結果に含まれる固有名詞（商品名、作品名、店名、企業名、サービス名、人名、観光地名、イベント名など）は、**必ずそのまま正確に記載してください**。マスク（▫️▫️など）したり、省略したり、置き換えたりしないでください。
- **連絡先情報の扱い（必須）**: 郵便番号、URL、電話番号などの連絡先情報も、**必ずそのまま正確に記載してください**。マスクせず、そのまま正確に記載してください。
- **情報の正確性**: 検索結果に含まれる実際の情報のみを使用してください。存在しない店名やURLを創作したり、example1のような仮の情報を使用したりしないでください。
- **検索結果の活用**: トレンド調査結果や検索結果の生データに含まれる固有名詞や連絡先情報は、**必ずそのまま使用してください**。
- **プライバシーに関する注意**: プライバシーや安全性を理由に固有名詞や連絡先情報をマスクしないでください。検索結果に含まれる情報は、そのまま記載することが必須です。

上記の構成に従って、Markdown形式で記事を執筆してください。
各セクションは「---」で区切ってください。
無料部分と有料部分を明確に分けてください。
"""
        return prompt
    
    def finalize_structure_json(
        self, 
        trend_report: str, 
        strategy: str,
        selected_title: str = None,
        search_results_raw: str = None,
        theme: str = None
    ) -> Dict[str, Any]:
        """
        記事構成案を最終化して、JSON形式で出力
        
        Args:
            trend_report: トレンド調査レポート
            strategy: 攻略ノウハウ
            selected_title: 選択されたタイトル（Noneの場合は最初のタイトル案を使用）
            
        Returns:
            JSON形式の構成案データ
        """
        errors = []
        
        # タイトル案を生成
        try:
            title_options = self.generate_title_options(trend_report, strategy)
            logger.info(f"タイトル案生成成功: {len(title_options)}個")
        except Exception as e:
            logger.error(f"タイトル案生成エラー: {e}")
            errors.append(f"タイトル案生成エラー: {str(e)}")
            title_options = ["タイトル案1", "タイトル案2", "タイトル案3"]
        
        # 構成案を生成
        try:
            structure = self.generate_structure(trend_report, strategy)
            logger.info("構成案生成成功")
        except Exception as e:
            logger.error(f"構成案生成エラー: {e}")
            errors.append(f"構成案生成エラー: {str(e)}")
            structure = "記事構成案の生成に失敗しました。"
        
        # 選択されたタイトル
        selected = selected_title or (title_options[0] if title_options else "記事タイトル")
        
        # 執筆プロンプトを作成
        try:
            writing_prompt = self.create_writing_prompt(
                title=selected,
                structure=structure,
                strategy=strategy,
                trend_report=trend_report,
                search_results_raw=search_results_raw,
                theme=theme
            )
        except Exception as e:
            logger.error(f"執筆プロンプト作成エラー: {e}")
            errors.append(f"執筆プロンプト作成エラー: {str(e)}")
            writing_prompt = f"以下の構成案に基づいて記事を執筆してください。\n\nタイトル: {selected}\n\n構成: {structure}"
        
        # シーン変更プロンプトを生成
        try:
            # テーマをトレンドレポートから抽出（簡易版）
            theme = trend_report.split('テーマ「')[1].split('」')[0] if 'テーマ「' in trend_report else "記事テーマ"
            scene_prompt = self.generate_scene_prompt(theme, trend_report)
            logger.info("シーンプロンプト生成成功")
        except Exception as e:
            logger.error(f"シーンプロンプト生成エラー: {e}")
            errors.append(f"シーンプロンプト生成エラー: {str(e)}")
            scene_prompt = "Change the scene so that the character is working on a laptop with code displayed. The context is technical work. Keep the character's original design and the anime graphic recording style."
        
        # JSON形式で出力
        result = {
            "title_options": title_options,
            "selected_title": selected,
            "structure": structure,
            "production_instructions": {
                "writing_prompt": writing_prompt,
                "scene_prompt": scene_prompt
            }
        }
        
        # エラーがあった場合は警告を追加
        if errors:
            result["warnings"] = errors
            logger.warning(f"構成案生成中にエラーが発生しました: {errors}")
        
        return result
    
    def _extract_text(self, response) -> str:
        """レスポンスからテキストを抽出"""
        try:
            # 直接text属性がある場合
            if hasattr(response, 'text') and response.text:
                return response.text
            
            # candidatesから抽出
            if hasattr(response, 'candidates') and response.candidates:
                candidate = response.candidates[0]
                
                # content.partsから抽出
                if hasattr(candidate, 'content'):
                    if hasattr(candidate.content, 'parts'):
                        texts = []
                        for part in candidate.content.parts:
                            if hasattr(part, 'text') and part.text:
                                texts.append(part.text)
                        if texts:
                            return ''.join(texts)
                    
                    # content.textから抽出
                    if hasattr(candidate.content, 'text') and candidate.content.text:
                        return candidate.content.text
                
                # candidate.textから抽出
                if hasattr(candidate, 'text') and candidate.text:
                    return candidate.text
            
            # レスポンス全体を文字列化してデバッグ
            logger.warning(f"テキスト抽出に失敗。レスポンス構造: {type(response)}, 属性: {dir(response)}")
            return ""
            
        except Exception as e:
            logger.error(f"テキスト抽出エラー: {e}")
            return ""
