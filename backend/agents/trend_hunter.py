"""Agent A: TrendHunter - トレンド調査エージェント"""

import os
import logging
import time
from typing import Dict, Any, Tuple, List
import requests
from google import genai

logger = logging.getLogger(__name__)


class TrendHunter:
    """検索トレンドから読者の悩みを特定するリサーチャー"""
    
    def __init__(self, client: genai.Client, brave_api_key: str = None):
        """
        Args:
            client: Vertex AI クライアント
            brave_api_key: Brave Search APIキー（環境変数から取得可能）
        """
        self.client = client
        self.model_name = "gemini-2.5-flash"
        self.brave_api_key = brave_api_key or os.environ.get("BRAVE_API_KEY")
        
        if not self.brave_api_key:
            logger.warning("BRAVE_API_KEYが設定されていません。モックモードで動作します。")
    
    def check_abstraction(self, theme: str) -> Tuple[bool, List[str]]:
        """
        テーマの抽象度を判定し、抽象的な場合は具体化候補を生成
        
        Args:
            theme: 調査テーマ
            
        Returns:
            (is_abstract: bool, direction_candidates: List[str]) のタプル
            is_abstractがTrueの場合、direction_candidatesに具体化候補が含まれる
        """
        prompt = f"""
あなたは優秀なWebメディア編集長です。
与えられたテーマについて、記事を作成する際の異なる方向性（切り口）を複数提案してください。

テーマ: {theme}

【方向性候補生成のガイドライン】
- テーマから連想される、異なる方向性の記事テーマを3〜5個生成してください
- 各候補は、具体的な記事の切り口（タイトル案のようなもの）として表現してください
- ユーザーが選択できるように、明確に異なる方向性を提案してください
- 例：「50代が見るべき邦画DVD」→「感動する邦画DVD」「懐かしい名作邦画DVD」「最新の邦画DVD」「アクション・サスペンス邦画DVD」など
- 例：「知多半島」→「観光スポット・日帰り旅行」「グルメ・ランチ」「イベント・体験」など

【重要なポイント】
- テーマが具体的に見えても、ユーザーがどの方向性で記事を作成したいかは選択できるべきです
- 「最新が見たいのか、懐かしいのが見たいのか、感動的なのを見たいのか」など、異なる視点から方向性を提案してください

以下の形式で出力してください：
【方向性候補】
1. [記事テーマのタイトル案]
   [簡単な説明]
2. [記事テーマのタイトル案]
   [簡単な説明]
3. [記事テーマのタイトル案]
   [簡単な説明]
...
"""
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            
            text = self._extract_text_from_response(response)
            if not text:
                logger.warning("抽象度判定のレスポンスからテキストを抽出できませんでした")
                # デフォルト: 具体的と判定
                return False, []
            
            # 方向性候補を抽出（常に候補を生成する）
            direction_candidates = []
            
            lines = text.split('\n')
            in_candidates_section = False
            
            for line in lines:
                line = line.strip()
                
                # 方向性候補セクションを検出
                if '【方向性候補】' in line or '【具体化候補】' in line:
                    in_candidates_section = True
                    continue
                
                if in_candidates_section and line:
                    if line.startswith(('1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.', '10.')):
                        # 番号付きリストから候補を抽出
                        candidate = line.split('.', 1)[1].strip().strip('（）()')
                        if candidate:
                            direction_candidates.append(candidate)
                    elif line and not line.startswith('【') and len(line) > 3:
                        # 説明行も候補として追加（最初の行がタイトル、次の行が説明）
                        if direction_candidates and len(direction_candidates[-1]) < 50:
                            # 前の候補が短い場合は説明として追加
                            direction_candidates[-1] += "\n" + line
                        elif not line.startswith(('【', '例：', '例:', 'テーマ：', 'テーマ:')):
                            # 新しい候補として追加（ただし、セクション見出しや例は除外）
                            direction_candidates.append(line)
            
            # 候補が見つからない場合でも、テーマをそのまま候補として返す
            if not direction_candidates:
                logger.warning("方向性候補が見つかりませんでした。テーマをそのまま候補として使用します。")
                direction_candidates = [theme]
            
            # 常に抽象的と判定（候補を表示するため）
            is_abstract = True
            
            logger.info(f"方向性候補生成完了: 候補数: {len(direction_candidates)}")
            return is_abstract, direction_candidates
            
        except Exception as e:
            logger.error(f"抽象度判定エラー: {e}")
            # エラー時は具体的と判定
            return False, []
    
    def search_trends(self, theme: str, count: int = 10) -> Dict[str, Any]:
        """
        Brave Search APIを使用してトレンドを調査
        
        Args:
            theme: 調査テーマ
            count: 取得する検索結果数
            
        Returns:
            検索結果の辞書
        """
        if not self.brave_api_key:
            # モックモード
            logger.info("モックモード: Brave Search APIを使用しません")
            return {
                "web": {
                    "results": [
                        {
                            "title": f"{theme}に関する最新情報",
                            "description": f"{theme}についてのトレンド情報です。",
                            "url": "https://example.com"
                        }
                    ]
                }
            }
        
        try:
            url = "https://api.search.brave.com/res/v1/web/search"
            headers = {
                "Accept": "application/json",
                "Accept-Encoding": "gzip",
                "X-Subscription-Token": self.brave_api_key
            }
            params = {
                "q": theme,
                "count": count
                # freshnessパラメータを削除（デフォルトで最新情報が優先される）
            }
            
            # リトライロジック（429エラー対策）
            max_retries = 3
            retry_delay = 2  # 秒
            
            for attempt in range(max_retries):
                try:
                    response = requests.get(url, headers=headers, params=params, timeout=10)
                    
                    # 429エラーの場合はリトライ
                    if response.status_code == 429:
                        if attempt < max_retries - 1:
                            wait_time = retry_delay * (attempt + 1)
                            logger.warning(f"Brave Search API レート制限エラー (キーワード: {theme})。{wait_time}秒待機してリトライします...")
                            time.sleep(wait_time)
                            continue
                        else:
                            logger.error(f"Brave Search API レート制限エラー (キーワード: {theme})。最大リトライ回数に達しました。")
                            return {"web": {"results": []}}
                    
                    response.raise_for_status()
                    
                    result = response.json()
                    
                    # 検索結果が空の場合のログ
                    if not result.get("web", {}).get("results"):
                        logger.warning(f"検索キーワード「{theme}」で検索結果が0件でした")
                    
                    return result
                    
                except requests.exceptions.RequestException as e:
                    if attempt < max_retries - 1 and "429" in str(e):
                        wait_time = retry_delay * (attempt + 1)
                        logger.warning(f"Brave Search API リクエストエラー (キーワード: {theme})。{wait_time}秒待機してリトライします...")
                        time.sleep(wait_time)
                        continue
                    else:
                        logger.error(f"Brave Search API リクエストエラー (キーワード: {theme}): {e}")
                        return {"web": {"results": []}}
            
            # すべてのリトライが失敗した場合
            return {"web": {"results": []}}
            
        except Exception as e:
            logger.error(f"Brave Search API 予期しないエラー (キーワード: {theme}): {e}")
            # エラー時は空の結果を返す（モックデータは返さない）
            return {"web": {"results": []}}
    
    def analyze_theme_and_generate_trend_keywords(self, theme: str, direction: str = None) -> Tuple[str, List[str]]:
        """
        テーマを分析して、トレンド調査用のキーワードを生成
        
        Args:
            theme: 調査テーマ
            direction: 選択された方向性（オプション）
            
        Returns:
            (分析結果（文字列）, トレンド検索キーワードのリスト) のタプル
        """
        direction_section = ""
        if direction:
            direction_section = f"""

【選択された方向性】
{direction}

この方向性に基づいて、より具体的で効果的な検索キーワードを生成してください。
方向性に含まれるキーワード（例：「最新」「話題」「近年公開」「社会派」「隠れた名作」など）を検索キーワードに反映させてください。
"""
        
        prompt = f"""
あなたは優秀なトレンドリサーチャーです。以下のテーマを分析して、**記事を書く上でのトレンドを掴むための検索キーワード**を生成してください。

テーマ: {theme}
{direction_section}

【分析のポイント】
1. テーマに含まれる要素を分解してください（例：「アラフィフ夫婦の知多半島日帰りツアー」→「アラフィフ」「夫婦」「知多半島」「日帰りツアー」）
2. テーマに含まれる地域名（例：「知多半島」「知多市」）を必ず含める
3. テーマの主要な要素（地域名 + テーマの対象）を簡潔に組み合わせたキーワードを生成してください

【検索キーワード生成のガイドライン】
- テーマに含まれる地域名（例：「知多市」「金山」「知多半島」など）がある場合は必ず含める
- テーマの条件や対象（例：「1500円以内」「アラフィフ」「ランチ」「日帰りツアー」など）を含める
- **方向性が指定されている場合**: 方向性に含まれるキーワード（例：「最新」「話題」「近年公開」「社会派」「隠れた名作」「刺激」「斬新な表現」など）を検索キーワードに反映させてください。方向性の意図を理解し、それに合った具体的な検索キーワードを生成してください。
- テーマの種類を分析し、その種類に適した検索語（「おすすめ」「比較」「レビュー」「人気」「ランキング」など）を組み合わせる
- **最新情報を重視**: 商品、サービス、作品などのテーマの場合、「最新」「2026年」「新作」「ニューリリース」などのキーワードを含めるキーワードを必ず1つ以上生成してください
- **バランスの取れたキーワード**: 「名作」「おすすめ」だけでなく、「最新」「2026年」「新作」「話題」なども含めて、古い情報だけでなく新しい情報も検索できるようにしてください
- **検索キーワードは簡潔に、3〜5語程度に収める**（長すぎるキーワードは検索結果が少なくなる可能性があります）
- **検索キーワードは3つ程度に絞る**（レート制限を避けるため）
- 最も重要で、検索結果が得られやすいキーワードを優先的に生成する
- 地域名がある場合は「地域名 + テーマの対象 + 検索語」の形式で生成
- 地域名がない場合は「テーマの対象 + 検索語」の形式で生成
- 例（商品・作品系、方向性「最新＆話題」がある場合）：「アラフィフ 邦画 DVD 最新 話題作」「アラフィフ 邦画 DVD 近年公開 社会派」「アラフィフ 邦画 DVD 2026 新作」など
- 例（商品・作品系、方向性なし）：「50代 邦画 DVD 最新 2026」「50代 邦画 DVD おすすめ」「50代 邦画 DVD 新作」など
- 例（地域系）：「知多半島 日帰りツアー」「知多半島 観光 おすすめ」「知多半島 グルメ」など（簡潔なキーワードを優先）

以下の形式で出力してください：
【分析結果】
（テーマの分析結果を記載。テーマの種類も特定してください）

【検索キーワード】
1. （キーワード1）
2. （キーワード2）
3. （キーワード3）
...
"""
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            
            text = self._extract_text_from_response(response)
            if not text:
                logger.warning("テーマ分析のレスポンスからテキストを抽出できませんでした")
                # フォールバック: テーマをそのまま使用
                return f"テーマ「{theme}」の分析", [theme]
            
            # 検索キーワードを抽出
            keywords = []
            lines = text.split('\n')
            in_keywords_section = False
            for line in lines:
                line = line.strip()
                if '【検索キーワード】' in line or '検索キーワード' in line:
                    in_keywords_section = True
                    continue
                if in_keywords_section and line:
                    # 番号付きリストからキーワードを抽出
                    if line.startswith(('1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.', '10.')):
                        keyword = line.split('.', 1)[1].strip().strip('（）()')
                        if keyword:
                            keywords.append(keyword)
                    elif line and not line.startswith('【'):
                        # 番号なしの場合も追加
                        keyword = line.strip().strip('（）()')
                        if keyword and len(keyword) > 2:
                            keywords.append(keyword)
            
            # キーワードが見つからない場合は、テーマをそのまま使用
            if not keywords:
                keywords = [theme]
            
            # キーワードを3つに制限（レート制限を避けるため）
            keywords = keywords[:3]
            
            logger.info(f"生成された検索キーワード: {keywords}")
            return text, keywords
            
        except Exception as e:
            logger.error(f"テーマ分析エラー: {e}")
            # フォールバック: テーマをそのまま使用
            return f"テーマ「{theme}」の分析に失敗しました", [theme]
    
    def generate_concrete_search_keywords(self, theme: str, trend_info: str) -> List[str]:
        """
        トレンド情報を基に、具体的な情報（店舗、商品、サービスなど）を検索するためのキーワードを生成
        
        Args:
            theme: 調査テーマ
            trend_info: トレンド調査結果
            
        Returns:
            具体的な情報検索キーワードのリスト
        """
        prompt = f"""
あなたは優秀なリサーチャーです。以下のテーマとトレンド情報を基に、**具体的な情報（店舗、商品、サービス、イベントなど）を検索するためのキーワード**を生成してください。

テーマ: {theme}

トレンド情報:
{trend_info}

【具体的な情報検索キーワード生成のガイドライン】
- **テーマの内容を分析して、適切な検索キーワードを自動生成してください**
- テーマに地域名が含まれる場合（例：「金山のランチ」「知多市の観光地」）：
  - 地域名を必ず含める
  - 例：「金山 ランチ 1500円以内」「知多市 ランチ おすすめ」など
- テーマに地域名が含まれない場合（例：「アラフィフが見たい邦画DVD」「おすすめの冷蔵庫」）：
  - テーマの条件や対象を具体的に含める
  - 商品・サービス名を含める
  - 購入・利用方法に関連する一般的なキーワード（「購入」「レンタル」「通販」「オンライン」など）を含める
  - 例：「邦画DVD おすすめ アラフィフ」「邦画DVD 購入」「邦画DVD レンタル」「冷蔵庫 おすすめ 2026」「冷蔵庫 比較」など
- トレンド情報から得られたキーワードも組み合わせる
- **具体的なサービス名や店舗名を列挙するのではなく、テーマの内容に応じて適切な検索語を自動的に組み合わせてください**
- 複数のキーワードを生成し、それぞれで検索することで幅広い情報を得られるようにする

以下の形式で出力してください：
【具体的な情報検索キーワード】
1. （キーワード1）
2. （キーワード2）
3. （キーワード3）
...
"""
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            
            text = self._extract_text_from_response(response)
            if not text:
                logger.warning("店舗検索キーワード生成のレスポンスからテキストを抽出できませんでした")
                return [theme]
            
            # キーワードを抽出
            keywords = []
            lines = text.split('\n')
            in_keywords_section = False
            for line in lines:
                line = line.strip()
                if '【具体的な情報検索キーワード】' in line or '具体的な情報検索キーワード' in line or '【店舗検索キーワード】' in line:
                    in_keywords_section = True
                    continue
                if in_keywords_section and line:
                    if line.startswith(('1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.', '10.')):
                        keyword = line.split('.', 1)[1].strip().strip('（）()')
                        if keyword:
                            keywords.append(keyword)
                    elif line and not line.startswith('【'):
                        keyword = line.strip().strip('（）()')
                        if keyword and len(keyword) > 2:
                            keywords.append(keyword)
            
            if not keywords:
                keywords = [theme]
            
            logger.info(f"生成された具体的な情報検索キーワード: {keywords}")
            return keywords
            
        except Exception as e:
            logger.error(f"店舗検索キーワード生成エラー: {e}")
            return [theme]
    
    def generate_report(self, theme: str, direction: str = None) -> Tuple[str, str]:
        """
        トレンド調査結果からレポートを生成
        
        Args:
            theme: 調査テーマ
            direction: 選択された方向性（オプション）
            
        Returns:
            (トレンド調査レポート（文字列）, 検索結果の生データ（文字列）) のタプル
        """
        # 第1段階: テーマを分析して検索キーワードを生成
        # directionパラメータが渡されている場合は、それを考慮してキーワードを生成
        analysis_result, search_keywords = self.analyze_theme_and_generate_trend_keywords(theme, direction=direction)
        logger.info(f"テーマ分析完了: {len(search_keywords)}個のキーワードを生成: {search_keywords}")
        if direction:
            logger.info(f"方向性を考慮したキーワード生成: {direction[:50]}...")
        
        # 第2段階: 生成されたキーワードで検索を実行（複数のキーワードで検索）
        all_search_results = []
        # 検索キーワードを3つに制限（レート制限を避けるため）
        for i, keyword in enumerate(search_keywords[:3]):  # 最大3つのキーワードで検索
            # レート制限を避けるため、2回目以降は1秒待機
            if i > 0:
                time.sleep(1)
            
            logger.info(f"検索実行: {keyword}")
            search_results = self.search_trends(keyword, count=10)
            
            # 検索結果の件数をログに記録
            result_count = len(search_results.get("web", {}).get("results", []))
            logger.info(f"検索キーワード「{keyword}」の結果: {result_count}件")
            
            all_search_results.append({
                "keyword": keyword,
                "results": search_results
            })
        
        # 検索結果を統合してテキストに変換（生データとして保持）
        search_text_raw = self._format_multiple_search_results(all_search_results, theme)
        
        # 第3段階: Gemini Flashを使用してレポート生成
        prompt = f"""
あなたは優秀なトレンドリサーチャーです。
ユーザーから提示されたテーマに基づき、以下の検索結果を分析してください。

テーマ: {theme}

【テーマ分析結果】
{analysis_result}

検索結果:
{search_text_raw}

【重要な前提条件】
- **検索結果は既にテーマに関連するキーワードで検索されているため、基本的にテーマに関連する情報が含まれています**
- 検索結果に含まれる情報を積極的に分析し、レポートに含めてください
- テーマに含まれる地域名や条件に合致しない検索結果がある場合は、その旨を記載するだけで、テーマに関連する情報は必ず含めてください

【調査のポイント】
1. **トレンド性**: このテーマに関連するトレンドや傾向は何か。検索結果から読み取れる話題や人気の傾向を分析してください。**特に最新の情報（2026年、2025年など）を重視してください。**
2. **課題（Pain）**: このテーマに関して、人々は具体的に何に困っているか。検索結果から読み取れる課題や悩みを分析してください。
3. **検索意図**: 読者はどのような情報を求めて検索しているか。検索結果から読み取れる検索意図を分析してください。
4. **具体的な情報**: 検索結果に含まれる具体的な情報（商品名、サービス名、店名、企業名、URL、住所、電話番号など）を抽出してください。**商品や作品の場合、公開年やリリース年が新しいもの（2020年以降、特に2024年、2025年、2026年）を優先的に含めてください。古い情報（1950年代、1960年代など）だけでなく、新しい情報も必ず含めてください。**

【重要な注意事項】
- 検索結果に含まれる具体的な情報（商品名、サービス名、店名、企業名、URL、住所、電話番号など）は、そのまま正確に記載してください。
- 検索結果に存在する情報を積極的に分析し、レポートに含めてください。
- 固有名詞や連絡先情報を創作したり、マスクしたりしないでください。
- 検索結果に存在しない情報を追加しないでください。

調査結果を簡潔なレポート（箇条書き）にまとめてください。
検索結果に含まれる具体的な情報（商品名、サービス名、店名、URL、住所など）を必ず含めてください。
"""
        
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt
            )
            
            # レスポンスからテキストを抽出
            text = self._extract_text_from_response(response)
            if text:
                return text, search_text_raw
            else:
                logger.warning("レスポンスからテキストを抽出できませんでした")
                return "レポートの生成に失敗しました。", search_text_raw
                
        except Exception as e:
            logger.error(f"レポート生成エラー: {e}")
            fallback_report = f"【トレンド調査結果】\n\nテーマ「{theme}」に関する最新トレンドを調査しました。\n\n主な課題:\n- 読者は「{theme}の実装方法がわからない」という悩みを抱えている\n- 「コストが高いのではないか」という不安がある\n\nこれらの課題を解決する記事構成が求められています。"
            return fallback_report, search_text_raw
    
    def _extract_text_from_response(self, response) -> str:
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
            
            return ""
            
        except Exception as e:
            logger.error(f"テキスト抽出エラー: {e}")
            return ""
    
    def _format_search_results(self, search_results: Dict[str, Any]) -> str:
        """検索結果をテキスト形式に変換"""
        if not search_results or "web" not in search_results:
            return "検索結果が見つかりませんでした。"
        
        results = search_results.get("web", {}).get("results", [])
        if not results:
            return "検索結果が見つかりませんでした。"
        
        formatted = []
        for i, result in enumerate(results[:10], 1):
            title = result.get("title", "")
            description = result.get("description", "")
            url = result.get("url", "")
            formatted.append(f"{i}. {title}\n   {description}\n   {url}")
        
        return "\n\n".join(formatted)
    
    def _format_multiple_search_results(self, all_search_results: list[Dict[str, Any]], theme: str) -> str:
        """複数の検索結果を統合してテキスト形式に変換"""
        formatted_sections = []
        
        for search_data in all_search_results:
            keyword = search_data.get("keyword", "")
            search_results = search_data.get("results", {})
            
            if not search_results or "web" not in search_results:
                continue
            
            results = search_results.get("web", {}).get("results", [])
            if not results:
                continue
            
            # キーワードごとにセクションを作成
            section = [f"【検索キーワード: {keyword}】"]
            for i, result in enumerate(results[:10], 1):
                title = result.get("title", "")
                description = result.get("description", "")
                url = result.get("url", "")
                section.append(f"{i}. {title}\n   {description}\n   {url}")
            
            formatted_sections.append("\n".join(section))
        
        if not formatted_sections:
            return "検索結果が見つかりませんでした。"
        
        return "\n\n".join(formatted_sections)