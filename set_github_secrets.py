#!/usr/bin/env python3
"""
.envファイルの内容をGitHub ActionsのSecretsに一括設定するスクリプト

使用方法:
1. GitHub CLI (gh) をインストール: brew install gh
2. GitHub CLIにログイン: gh auth login
3. このスクリプトを実行: python3 set_github_secrets.py

または、GitHub APIトークンを使用する場合:
GITHUB_TOKEN=your_token python3 set_github_secrets.py
"""

import os
import re
import subprocess
import sys
from pathlib import Path

def get_repo_from_git():
    """GitリポジトリからリモートURLを取得"""
    try:
        result = subprocess.run(
            ['git', 'remote', 'get-url', 'origin'],
            capture_output=True,
            text=True,
            check=True
        )
        url = result.stdout.strip()
        # https://github.com/owner/repo.git または git@github.com:owner/repo.git から抽出
        match = re.search(r'github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$', url)
        if match:
            return match.group(1)
    except subprocess.CalledProcessError:
        pass
    return None

def check_gh_cli():
    """GitHub CLIがインストールされているか確認"""
    try:
        subprocess.run(['gh', '--version'], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False

def check_gh_auth():
    """GitHub CLIにログインしているか確認"""
    try:
        result = subprocess.run(
            ['gh', 'auth', 'status'],
            capture_output=True,
            text=True,
            check=True
        )
        return True
    except subprocess.CalledProcessError:
        return False

def set_secret(gh_cli, repo, key, value):
    """GitHub Secretを設定"""
    if gh_cli:
        # GitHub CLIを使用
        try:
            process = subprocess.Popen(
                ['gh', 'secret', 'set', key, '--repo', repo],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            stdout, stderr = process.communicate(input=value)
            if process.returncode == 0:
                return True, stdout
            else:
                return False, stderr
        except Exception as e:
            return False, str(e)
    else:
        # GitHub APIを使用（実装は省略 - 必要に応じて追加）
        return False, "GitHub CLIが必要です"

def parse_env_file(env_file):
    """.envファイルをパース"""
    secrets = {}
    
    if not env_file.exists():
        print(f"❌ エラー: .envファイルが見つかりません: {env_file}")
        print("   env_template.mdをコピーして.envファイルを作成してください。")
        sys.exit(1)
    
    with open(env_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            
            # 空行とコメント行をスキップ
            if not line or line.startswith('#'):
                continue
            
            # KEY=VALUE形式の行を処理
            if '=' in line:
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip()
                
                # 空の値はスキップ
                if not value:
                    continue
                
                # プレースホルダー値はスキップ
                if value.startswith('your_'):
                    continue
                
                secrets[key] = value
    
    return secrets

def main():
    print("=" * 60)
    print(".envファイルの内容をGitHub Secretsに設定します")
    print("=" * 60)
    print()
    
    # リポジトリ情報を取得
    repo = get_repo_from_git()
    if not repo:
        print("❌ エラー: Gitリポジトリが見つかりません。")
        print("   このスクリプトはGitリポジトリ内で実行してください。")
        sys.exit(1)
    
    print(f"📦 リポジトリ: {repo}")
    print()
    
    # .envファイルのパス
    env_file = Path(".env")
    
    # GitHub CLIの確認
    use_gh_cli = check_gh_cli()
    if not use_gh_cli:
        print("⚠️  警告: GitHub CLI (gh) がインストールされていません。")
        print("   インストール方法: brew install gh")
        print("   または、GitHub APIトークンを使用してください。")
        sys.exit(1)
    
    # GitHub CLIの認証確認
    if not check_gh_auth():
        print("❌ エラー: GitHub CLIにログインしていません。")
        print("   ログイン方法: gh auth login")
        sys.exit(1)
    
    # .envファイルをパース
    secrets = parse_env_file(env_file)
    
    if not secrets:
        print("⚠️  警告: .envファイルに設定可能な環境変数が見つかりませんでした。")
        sys.exit(0)
    
    print(f"📋 見つかった環境変数: {len(secrets)}個")
    print()
    
    # 各Secretを設定
    success_count = 0
    fail_count = 0
    skipped_count = 0
    
    for key, value in secrets.items():
        print(f"🔐 設定中: {key}")
        
        success, message = set_secret(use_gh_cli, repo, key, value)
        
        if success:
            print(f"✅ 成功: {key}")
            success_count += 1
        else:
            print(f"❌ 失敗: {key}")
            if message:
                print(f"   エラー: {message.strip()}")
            fail_count += 1
        print()
    
    # 結果を表示
    print("=" * 60)
    print("完了しました！")
    print("=" * 60)
    print(f"✅ 成功: {success_count}個")
    if fail_count > 0:
        print(f"❌ 失敗: {fail_count}個")
    print()
    print("設定されたSecretsを確認するには:")
    print(f"  gh secret list --repo {repo}")
    print()
    print("または、GitHubのWeb UIで確認:")
    print(f"  https://github.com/{repo}/settings/secrets/actions")

if __name__ == "__main__":
    main()

