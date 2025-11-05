#!/bin/bash
# .envファイルの内容をGitHub ActionsのSecretsに一括設定するスクリプト
# 
# 使用方法:
# 1. GitHub CLI (gh) をインストール: brew install gh
# 2. GitHub CLIにログイン: gh auth login
# 3. このスクリプトを実行: ./set_github_secrets.sh

set -e

# リポジトリ情報を取得
REPO=$(git remote get-url origin | sed -E 's|.*github.com[:/](.+/.+)\.git|\1|' | sed 's|\.git$||')
echo "リポジトリ: $REPO"

# .envファイルのパス
ENV_FILE=".env"

# .envファイルが存在するか確認
if [ ! -f "$ENV_FILE" ]; then
    echo "エラー: .envファイルが見つかりません: $ENV_FILE"
    echo "env_template.mdをコピーして.envファイルを作成してください。"
    exit 1
fi

# GitHub CLIがインストールされているか確認
if ! command -v gh &> /dev/null; then
    echo "エラー: GitHub CLI (gh) がインストールされていません。"
    echo "インストール方法: brew install gh"
    exit 1
fi

# GitHub CLIにログインしているか確認
if ! gh auth status &> /dev/null; then
    echo "エラー: GitHub CLIにログインしていません。"
    echo "ログイン方法: gh auth login"
    exit 1
fi

echo "=========================================="
echo ".envファイルの内容をGitHub Secretsに設定します"
echo "=========================================="
echo ""

# .envファイルを読み込んで、各行を処理
while IFS= read -r line || [ -n "$line" ]; do
    # 空行とコメント行をスキップ
    if [[ -z "$line" ]] || [[ "$line" =~ ^[[:space:]]*# ]]; then
        continue
    fi
    
    # KEY=VALUE形式の行を処理
    if [[ "$line" =~ ^([^=]+)=(.*)$ ]]; then
        KEY="${BASH_REMATCH[1]}"
        VALUE="${BASH_REMATCH[2]}"
        
        # 前後の空白を削除
        KEY=$(echo "$KEY" | xargs)
        VALUE=$(echo "$VALUE" | xargs)
        
        # 空の値はスキップ（未設定の環境変数）
        if [ -z "$VALUE" ]; then
            echo "⏭️  スキップ: $KEY (値が空)"
            continue
        fi
        
        # 値が 'your_*' パターンの場合はスキップ（プレースホルダー）
        if [[ "$VALUE" =~ ^your_.* ]]; then
            echo "⏭️  スキップ: $KEY (プレースホルダー値)"
            continue
        fi
        
        echo "🔐 設定中: $KEY"
        
        # GitHub Secretを設定
        if echo "$VALUE" | gh secret set "$KEY" --repo "$REPO"; then
            echo "✅ 成功: $KEY"
        else
            echo "❌ 失敗: $KEY"
        fi
        echo ""
    fi
done < "$ENV_FILE"

echo "=========================================="
echo "完了しました！"
echo "=========================================="
echo ""
echo "設定されたSecretsを確認するには:"
echo "  gh secret list --repo $REPO"
echo ""
echo "または、GitHubのWeb UIで確認:"
echo "  https://github.com/$REPO/settings/secrets/actions"

