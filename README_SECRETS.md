# GitHub Secrets一括設定ガイド

`.env`ファイルの内容をGitHub ActionsのSecretsに一括で設定する方法です。

## 前提条件

1. **GitHub CLI (gh) のインストール**
   ```bash
   brew install gh
   ```

2. **GitHub CLIにログイン**
   ```bash
   gh auth login
   ```
   ブラウザが開くので、GitHubアカウントで認証してください。

## 使用方法

### 方法1: Bashスクリプト（推奨）

```bash
./set_github_secrets.sh
```

### 方法2: Pythonスクリプト

```bash
python3 set_github_secrets.py
```

## スクリプトの動作

1. `.env`ファイルを読み込む
2. 空行、コメント行、空の値、プレースホルダー値（`your_*`）をスキップ
3. 各環境変数をGitHub Secretsに設定

## 設定されるSecrets

以下の環境変数が設定されます：

- `RAINDROP_TOKEN` - Raindrop APIトークン
- `WEBDAV_URL` - WebDAV URL
- `WEBDAV_USERNAME` - WebDAVユーザー名
- `WEBDAV_PASSWORD` - WebDAVパスワード
- `OBSIDIAN_PATH` - Obsidianパス
- `SYNC_DAYS_BACK` - 同期日数（新規追加）
- `COLLECTION_ID` - コレクションID（オプション）
- `LINK_SECTION_HEADING` - リンクセクションヘッダー（オプション）
- `DAILY_NOTE_PATH` - デイリーノートパス（オプション）
- プロファイル別設定（`_2`〜`_5`サフィックス付き）

## 確認方法

### GitHub CLIで確認

```bash
gh secret list --repo your-username/your-repo-name
```

### Web UIで確認

https://github.com/your-username/your-repo-name/settings/secrets/actions

## 注意事項

- `.env`ファイルはGitにコミットしないでください（`.gitignore`に含まれています）
- 機密情報（パスワード、トークンなど）は慎重に扱ってください
- Secretsは一度設定すると、Web UIからは値を確認できません（更新のみ可能）
- スクリプトは既存のSecretsを上書きします

## トラブルシューティング

### GitHub CLIにログインできない場合

```bash
gh auth login --web
```

### リポジトリが見つからない場合

```bash
git remote -v
```
でリモートリポジトリのURLを確認してください。

### 権限エラーが発生する場合

リポジトリのSettings > Secrets and variables > Actions で、適切な権限があるか確認してください。

