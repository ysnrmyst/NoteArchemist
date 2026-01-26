// DOM要素の取得
const themeInput = document.getElementById('themeInput');
const generateStructureBtn = document.getElementById('generateStructureBtn');
const writeArticleBtn = document.getElementById('writeArticleBtn');
const structureSection = document.getElementById('structureSection');
const resultSection = document.getElementById('resultSection');
const copyMarkdownBtn = document.getElementById('copyMarkdownBtn');
const markdownPreview = document.getElementById('markdownPreview');

// 現在のデータを保持
let currentStructureData = null;
let currentArticleData = null;

// エージェントカードとステータス要素
const agents = {
    trend: {
        card: document.getElementById('agent-trend'),
        status: document.getElementById('status-trend'),
        output: document.getElementById('output-trend')
    },
    editor: {
        card: document.getElementById('agent-editor'),
        status: document.getElementById('status-editor'),
        output: document.getElementById('output-editor')
    }
};

// ステータス更新関数
function updateAgentStatus(agentName, status, message = '') {
    const agent = agents[agentName];
    if (!agent) return;

    // ステータスバッジの更新
    agent.status.textContent = status;
    agent.status.className = `status-badge ${status.toLowerCase()}`;

    // カードの状態更新
    agent.card.classList.remove('active', 'completed');
    if (status === '処理中') {
        agent.card.classList.add('active');
    } else if (status === '完了') {
        agent.card.classList.add('completed');
    }

    // 出力の更新
    if (message) {
        agent.output.innerHTML = `<pre>${escapeHtml(message)}</pre>`;
    }
}

// HTMLエスケープ関数
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// 構成案生成のメイン関数
async function generateStructure() {
    const theme = themeInput.value.trim();
    
    if (!theme) {
        alert('テーマを入力してください');
        return;
    }

    // ボタンを無効化
    generateStructureBtn.disabled = true;
    generateStructureBtn.textContent = '生成中...';

    // 結果セクションを非表示
    structureSection.style.display = 'none';
    resultSection.style.display = 'none';

    // すべてのエージェントをリセット
    Object.keys(agents).forEach(key => {
        updateAgentStatus(key, '待機中', '');
    });

    try {
        // Agent A: Trend Hunter
        updateAgentStatus('trend', '処理中', 'リサーチを開始しています...');
        
        // API呼び出し
        const response = await fetch('/api/generate-structure', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ theme: theme })
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || '構成案の生成に失敗しました');
        }

        const data = await response.json();
        
        // エラーチェック
        if (data.error) {
            throw new Error(data.error + (data.detail ? '\n' + data.detail : ''));
        }
        
        // Trend Hunterの結果を表示
        updateAgentStatus('trend', '完了', data.trend_report);

        // Agent B: The Editor
        await delay(500);
        updateAgentStatus('editor', '処理中', '記事構成案を作成しています...');
        await delay(1000);
        
        const editorMessage = `【記事構成案】\n\nタイトル案:\n${data.structure.title_options.map((t, i) => `${i + 1}. 「${t}」`).join('\n')}\n\n記事構成:\n${data.structure.structure}`;
        
        // 警告がある場合は表示
        let finalEditorMessage = editorMessage;
        if (data.structure.warnings && data.structure.warnings.length > 0) {
            const warningMsg = `\n\n【警告】\n${data.structure.warnings.join('\n')}`;
            console.warn('構成案生成中の警告:', data.structure.warnings);
            finalEditorMessage = editorMessage + warningMsg;
        }
        
        updateAgentStatus('editor', '完了', finalEditorMessage);

        // 構成案データを保存
        currentStructureData = {
            theme: theme,
            editor: data.structure
        };
        
        // 構成案を表示
        displayStructure(currentStructureData);

    } catch (error) {
        console.error('エラーが発生しました:', error);
        alert(`構成案の生成中にエラーが発生しました: ${error.message}`);
        updateAgentStatus('trend', 'エラー', error.message);
        updateAgentStatus('editor', 'エラー', '');
    } finally {
        // ボタンを再有効化
        generateStructureBtn.disabled = false;
        generateStructureBtn.textContent = '構成案を生成';
    }
}

// 構成案の表示
function displayStructure(data) {
    const titleOptionsDiv = document.getElementById('titleOptions');
    const articleStructureTextarea = document.getElementById('articleStructure');
    const writingPromptTextarea = document.getElementById('writingPrompt');
    const scenePromptTextarea = document.getElementById('scenePrompt');

    // タイトル案をラジオボタンで表示（選択可能）
    titleOptionsDiv.innerHTML = '<ul style="list-style: none; padding: 0;">' + 
        data.editor.title_options.map((title, i) => 
            `<li style="margin: 10px 0;">
                <label style="display: flex; align-items: center; cursor: pointer;">
                    <input type="radio" name="selectedTitle" value="${i}" ${i === 0 ? 'checked' : ''} style="margin-right: 10px;">
                    <strong>${i + 1}. ${title}</strong>
                </label>
            </li>`
        ).join('') + 
        '</ul>';

    // 記事構成を編集可能なテキストエリアに表示
    articleStructureTextarea.value = data.editor.structure;

    // 執筆プロンプトを編集可能なテキストエリアに表示
    writingPromptTextarea.value = data.editor.production_instructions.writing_prompt;

    // 画像編集プロンプトを編集可能なテキストエリアに表示
    scenePromptTextarea.value = data.editor.production_instructions.scene_prompt;

    // 構成案セクションを表示
    structureSection.style.display = 'block';
    structureSection.scrollIntoView({ behavior: 'smooth' });
}

// 記事執筆のメイン関数
async function writeArticle() {
    if (!currentStructureData) {
        alert('構成案が生成されていません');
        return;
    }

    // ボタンを無効化
    writeArticleBtn.disabled = true;
    writeArticleBtn.textContent = '執筆中...';

    try {
        // 編集された内容を取得
        const selectedTitleRadio = document.querySelector('input[name="selectedTitle"]:checked');
        const selectedTitleIndex = selectedTitleRadio ? parseInt(selectedTitleRadio.value) : 0;
        const selectedTitle = currentStructureData.editor.title_options[selectedTitleIndex];
        
        const editedStructure = document.getElementById('articleStructure').value;
        const editedWritingPrompt = document.getElementById('writingPrompt').value;
        const editedScenePrompt = document.getElementById('scenePrompt').value;

        // 編集された内容で構成案を更新
        const updatedStructureData = {
            ...currentStructureData.editor,
            selected_title: selectedTitle,
            structure: editedStructure,
            production_instructions: {
                writing_prompt: editedWritingPrompt,
                scene_prompt: editedScenePrompt
            }
        };

        // API呼び出し
        const response = await fetch('/api/write-article', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                production_instructions: updatedStructureData.production_instructions,
                structure: updatedStructureData
            })
        });

        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || '記事の執筆に失敗しました');
        }

        const data = await response.json();
        
        // 記事データを保存（編集された構成案も含める）
        currentArticleData = {
            ...currentStructureData,
            editor: updatedStructureData,
            article: {
                article_text: data.article_text,
                markdown: data.markdown,
                scene_prompt: data.scene_prompt || editedScenePrompt
            }
        };
        
        // 最終結果を表示
        displayFinalResult(currentArticleData);

    } catch (error) {
        console.error('エラーが発生しました:', error);
        alert(`記事の執筆中にエラーが発生しました: ${error.message}`);
    } finally {
        // ボタンを再有効化
        writeArticleBtn.disabled = false;
        writeArticleBtn.textContent = 'この構成案で記事を執筆';
    }
}

// 最終結果の表示
function displayFinalResult(data) {
    const articleTitle = document.getElementById('articleTitle');
    const articleDate = document.getElementById('articleDate');
    const articleContent = document.getElementById('articleContent');
    const finalScenePrompt = document.getElementById('finalScenePrompt');

    // タイトル
    articleTitle.textContent = data.editor.selected_title;

    // 日付
    const now = new Date();
    articleDate.textContent = `作成日: ${now.getFullYear()}年${now.getMonth() + 1}月${now.getDate()}日`;

    // コンテンツ（MarkdownをHTMLに変換）
    const content = data.article.article_text;
    articleContent.innerHTML = convertMarkdownToHtml(content);

    // 結果セクションを表示
    resultSection.style.display = 'block';
    resultSection.scrollIntoView({ behavior: 'smooth' });
    
    // Markdown形式を生成してプレビューに表示
    markdownPreview.value = data.article.markdown;
    
    // 画像編集プロンプトを表示
    if (finalScenePrompt && data.article.scene_prompt) {
        finalScenePrompt.value = data.article.scene_prompt;
    }
}

// MarkdownをHTMLに変換（簡易版）
function convertMarkdownToHtml(markdown) {
    let html = markdown;
    // 見出し
    html = html.replace(/^### (.*$)/gim, '<h3>$1</h3>');
    html = html.replace(/^## (.*$)/gim, '<h2>$1</h2>');
    html = html.replace(/^# (.*$)/gim, '<h1>$1</h1>');
    // リスト
    html = html.replace(/^- (.*$)/gim, '<li>$1</li>');
    html = html.replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>');
    // コードブロック
    html = html.replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>');
    // 段落
    html = html.split('\n\n').map(p => p.trim() ? `<p>${p}</p>` : '').join('');
    return html;
}

// 遅延関数
function delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

// Markdownをクリップボードにコピー
async function copyMarkdownToClipboard() {
    if (!currentArticleData) {
        alert('記事が生成されていません');
        return;
    }
    
    const markdown = currentArticleData.article.markdown;
    
    try {
        await navigator.clipboard.writeText(markdown);
        
        // ボタンの状態を更新
        const originalText = copyMarkdownBtn.textContent;
        copyMarkdownBtn.textContent = '✓ コピー完了！';
        copyMarkdownBtn.classList.add('copied');
        
        setTimeout(() => {
            copyMarkdownBtn.textContent = originalText;
            copyMarkdownBtn.classList.remove('copied');
        }, 2000);
        
    } catch (err) {
        console.error('コピーに失敗しました:', err);
        
        // フォールバック: テキストエリアを選択してコピー
        markdownPreview.select();
        markdownPreview.setSelectionRange(0, 99999);
        try {
            document.execCommand('copy');
            alert('Markdown形式をコピーしました（フォールバック方式）');
        } catch (fallbackErr) {
            alert('コピーに失敗しました。手動でコピーしてください。');
        }
    }
}

// イベントリスナーの設定
generateStructureBtn.addEventListener('click', generateStructure);

writeArticleBtn.addEventListener('click', writeArticle);

themeInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter' && !generateStructureBtn.disabled) {
        generateStructure();
    }
});

if (copyMarkdownBtn) {
    copyMarkdownBtn.addEventListener('click', copyMarkdownToClipboard);
}

// 初期化
console.log('NoteAlchemist アプリケーションが読み込まれました');
