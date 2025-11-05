# Raindrop to Obsidian Sync

このプロジェクトは、RaindropのブックマークをObsidianに自動的に同期し、デイリーノートに関連リンクを追加するツールです。

## 機能

- RaindropのブックマークをObsidianのマークダウンファイルとして同期
- 同期されたブックマークをデイリーノートに関連リンクとして追加
- **Obsidian Web Clipperで取り込んだファイルをデイリーノートに自動リンク**
- GitHub Actionsによる自動実行（6時間ごと）

## セットアップ

### 1. リポジトリのクローン

```bash
git clone https://github.com/yourusername/raindrop2obsidian-pub.git
cd raindrop2obsidian-pub
```

### 2. GitHub Secretsの設定

GitHubリポジトリのSettings > Secrets and variables > Actionsで以下のシークレットを設定してください：

- `RAINDROP_TOKEN`: Raindrop APIのトークン
- `WEBDAV_USERNAME`: WebDAVのユーザー名
- `WEBDAV_PASSWORD`: WebDAVのパスワード
- `WEBDAV_URL`: WebDAVのURL
- `OBSIDIAN_PATH`: ObsidianのWebDAVパス

#### 複数プロファイル（_2〜_5）のサポート

同じリポジトリ内で複数のWebDAV/Obsidian/Raindropセットを順次処理できます。以下のサフィックス付き環境変数を設定してください（例は「_2」だが「_3」「_4」「_5」も同様）：

- `RAINDROP_TOKEN_2`
- `WEBDAV_URL_2`
- `WEBDAV_USERNAME_2`
- `WEBDAV_PASSWORD_2`
- `OBSIDIAN_PATH_2`
- `LINK_SECTION_HEADING_2`（任意）
- `DAILY_NOTE_PATH_2`（任意）
- `COLLECTION_ID_2`（任意；指定するとそのコレクションIDのみ処理）

注意: 各プロファイルで `RAINDROP_TOKEN_*` が未設定/空白の場合、そのプロファイルはスキップされます。既定（サフィックス無し）→ `_2` → `_3` → `_4` → `_5` の順で実行されます。

コレクションの対象制限:

- `COLLECTION_ID`（既定）や `COLLECTION_ID_2`〜`COLLECTION_ID_5` を設定すると、そのIDのコレクションのみ処理します。
- 未設定の場合は、アカウントの全コレクションが対象になります。

#### シークレットとActions環境変数のマッピング

GitHub Actions側では、`secrets.RAINDROP_TOKEN_2` などサフィックス付きSecretsを、ワークフロー内で同名の環境変数（`RAINDROP_TOKEN_2` 等）としてエクスポートしています。これにより `_2〜_5` も既定と同じロジックで実行されます。

#### プロファイル別の同期状態ファイル

プロファイル間の干渉を避けるため、同期タイムスタンプはプロファイルごとに分離されます。

- Raindrop同期: `last_sync.md`（既定）、`last_sync_2.md`〜`last_sync_5.md`
- Web Clipper同期: `last_web_clipper_sync.md`（既定）、`last_web_clipper_sync_2.md`〜`last_web_clipper_sync_5.md`

#### ファイル名の長さ制御（安全なアップロード/保存）

タイトルが長い場合でもエラーにならないように、以下のポリシーでファイル名を短縮します（ローカル一時/アップロード/内部リンク名で統一）。

- 先頭80文字 + `...` + 末尾の一部を残す中間省略方式
- URLエンコード後のパス全体長が安全域（約2000文字）を超えないよう追加調整

#### デイリーノートの自動作成とフォルダ生成

デイリーノートが存在しない場合は内容を生成してアップロードします。アップロード前に、`DAILY_NOTE_PATH` 配下の親フォルダが存在しないときは自動的に作成します。

### 3. ローカルでの実行（オプション）

環境変数を設定して実行：

```bash
export RAINDROP_TOKEN="your_token"
export WEBDAV_USERNAME="your_username"
export WEBDAV_PASSWORD="your_password"
export WEBDAV_URL="your_webdav_url"
export OBSIDIAN_PATH="your_obsidian_path"

python sync.py
python daily_note_linker.py
```

## 自動実行

GitHub Actionsワークフローが6時間ごとに自動的に実行されます。また、手動で実行することも可能です：

1. GitHubリポジトリの「Actions」タブに移動
2. 「Sync Raindrop to Obsidian」ワークフローを選択
3. 「Run workflow」ボタンをクリック

## 注意事項

- WebDAVの認証情報は安全に管理してください
- Raindrop APIのトークンは定期的に更新することをお勧めします
- 大量のブックマークがある場合、同期に時間がかかる可能性があります

### 既知の制約と推奨設定

- Raindrop APIはレート制限があります。大量の初回同期時は時間がかかる場合があります。
- WebDAVの実装によりファイル名やパス長の上限が異なるため、上記の短縮ロジックで安全側に倒しています。

## How It Works

1. GitHub Actions runs the sync script on a schedule (every 6 hours by default)
2. The script fetches all your bookmarks from Raindrop.io using their API
3. Each bookmark is converted to a Markdown file with proper frontmatter for Obsidian
4. The Markdown files are uploaded to your WebDAV storage
5. **The script also detects files created by Obsidian Web Clipper and links them to daily notes**
6. Obsidian can access these files via the WebDAV connection

## Setup Instructions

### 1. Get Your Raindrop API Token

1. Go to [Raindrop Developer Portal](https://app.raindrop.io/settings/integrations)
2. Create a new app
3. Copy the "Test token" - this is your API token

### 2. Configure GitHub Repository Secrets

Add the following secrets to your GitHub repository:

- `RAINDROP_TOKEN`: Your Raindrop API token
- `WEBDAV_USERNAME`: Your WebDAV username
- `WEBDAV_PASSWORD`: Your WebDAV password
- `WEBDAV_URL`: Your WebDAV server URL
- `OBSIDIAN_PATH`: Path to your Obsidian vault in WebDAV storage

To add these secrets:
1. Go to your repository on GitHub
2. Click on "Settings" > "Secrets and variables" > "Actions"
3. Click "New repository secret" and add each of the secrets listed above

### 3. Enable GitHub Actions

The workflow is already configured to run automatically every 6 hours. You can also trigger it manually:

1. Go to the "Actions" tab in your repository
2. Select the "Raindrop to Obsidian Sync" workflow
3. Click "Run workflow"

### 4. Configure Obsidian

1. Install the "WebDAV" plugin in Obsidian
2. Configure it with your WebDAV credentials:
   - URL: Your WebDAV server URL
   - Username: Your WebDAV username
   - Password: Your WebDAV password
3. Set the path to your vault in the WebDAV storage

## Customization

### Changing Sync Frequency

Edit the `.github/workflows/sync.yml` file and modify the cron schedule. The default is `0 */6 * * *` which runs every 6 hours.

### Modifying Markdown Format

If you want to change how the Markdown files are formatted, edit the `raindrop_to_markdown` function in `sync.py`.

### Web Clipper Integration

The system automatically detects files created by Obsidian Web Clipper and links them to your daily notes. The Web Clipper detection works by:

1. Scanning all markdown files in your Obsidian vault
2. Identifying files with Web Clipper characteristics (URLs in filename, specific frontmatter patterns)
3. Extracting creation dates from the frontmatter
4. Adding links to the appropriate daily notes

You can customize the Web Clipper detection patterns by modifying the `is_web_clipper_file` function in `web_clipper_sync.py`.

## Troubleshooting

### Checking Logs

If the sync isn't working as expected:

1. Go to the "Actions" tab in your repository
2. Click on the latest workflow run
3. Expand the "Run sync script" step to see the logs

### Common Issues

- **API Rate Limits**: Raindrop API has rate limits. If you have a large number of bookmarks, you might hit these limits.
- **WebDAV Connection**: Make sure your WebDAV credentials are correct and the server is accessible.
- **File Naming**: If you encounter issues with file names, check the `sanitize_filename` function in `sync.py`.
  - 現在は中間省略とパス長考慮による短縮を行っています（`get_safe_filename_with_path_length_check`）。ローカル一時/アップロード/内部リンク名を同一にしています。

### Daily notes upload failures (RemoteParentNotFound)

親ディレクトリがWebDAV上に存在しない場合に発生します。現在はアップロード前に親フォルダを自動作成するため、最新コードでは解消済みです。エラーが続く場合は`DAILY_NOTE_PATH`の綴りや権限を確認してください。

## License

This project is available under the MIT License. See the LICENSE file for more details.

This project is licensed under the MIT License - see the LICENSE file for details.

---

# 日本語版 (Japanese Version)

（日本語）このリポジトリは、Raindrop.ioのブックマークをGitHub ActionsとWebDAVを使用してObsidianノートに自動的に同期するワークフローを提供します。

## 仕組み

1. GitHub Actionsが定期的に同期スクリプトを実行します（デフォルトでは6時間ごと）
2. スクリプトはRaindrop.io APIを使用してブックマークを取得します
3. 各ブックマークはObsidian用のフロントマター付きMarkdownファイルに変換されます
4. MarkdownファイルはWebDAVストレージにアップロードされます
5. **スクリプトはObsidian Web Clipperで作成されたファイルも検出し、デイリーノートにリンクします**
6. ObsidianはWebDAV接続を通じてこれらのファイルにアクセスできます

## セットアップ手順

### 1. Raindrop APIトークンの取得

1. [Raindrop開発者ポータル](https://app.raindrop.io/settings/integrations)にアクセスします
2. 新しいアプリを作成します
3. 「テストトークン」をコピーします - これがあなたのAPIトークンです

### 2. GitHubリポジトリのシークレット設定

以下のシークレットをGitHubリポジトリに追加してください：

- `RAINDROP_TOKEN`: RaindropのAPIトークン
- `WEBDAV_USERNAME`: WebDAVのユーザー名
- `WEBDAV_PASSWORD`: WebDAVのパスワード
- `WEBDAV_URL`: WebDAVサーバーのURL
- `OBSIDIAN_PATH`: WebDAVストレージ内のObsidianボールトへのパス

これらのシークレットを追加するには：
1. GitHubでリポジトリにアクセスします
2. 「Settings」>「Secrets and variables」>「Actions」をクリックします
3. 「New repository secret」をクリックして、上記のシークレットを追加します

### 3. GitHub Actionsの有効化

ワークフローは既に6時間ごとに自動実行するよう設定されています。手動でトリガーすることもできます：

1. リポジトリの「Actions」タブに移動します
2. 「Raindrop to Obsidian Sync」ワークフローを選択します
3. 「Run workflow」をクリックします

### 4. Obsidianの設定

1. Obsidianで「WebDAV」プラグインをインストールします
2. WebDAVの認証情報で設定します：
   - URL: WebDAVサーバーのURL
   - ユーザー名: WebDAVのユーザー名
   - パスワード: WebDAVのパスワード
3. WebDAVストレージ内のボールトへのパスを設定します

## カスタマイズ

### 同期頻度の変更

`.github/workflows/sync.yml`ファイルを編集し、cronスケジュールを変更します。デフォルトは`0 */6 * * *`で、6時間ごとに実行されます。

### Markdownフォーマットの変更

Markdownファイルのフォーマット方法を変更したい場合は、`sync.py`の`raindrop_to_markdown`関数を編集してください。

### Web Clipper統合

システムはObsidian Web Clipperで作成されたファイルを自動的に検出し、デイリーノートにリンクします。Web Clipper検出は以下のように動作します：

1. Obsidianボールト内のすべてのMarkdownファイルをスキャン
2. Web Clipperの特徴を持つファイルを識別（ファイル名のURL、特定のフロントマターパターン）
3. フロントマターから作成日時を抽出
4. 適切なデイリーノートにリンクを追加

Web Clipper検出パターンは`web_clipper_sync.py`の`is_web_clipper_file`関数を編集することでカスタマイズできます。

## トラブルシューティング

### ログの確認

同期が期待通りに動作しない場合：

1. リポジトリの「Actions」タブに移動します
2. 最新のワークフロー実行をクリックします
3. 「Run sync script」ステップを展開してログを確認します

### よくある問題

- **APIレート制限**: Raindrop APIにはレート制限があります。ブックマークの数が多い場合、この制限に達する可能性があります。
- **WebDAV接続**: WebDAVの認証情報が正しいこと、サーバーにアクセス可能であることを確認してください。
- **ファイル名の問題**: ファイル名に関する問題が発生した場合は、`sync.py`の`sanitize_filename`関数を確認してください。

## ライセンス

このプロジェクトはMITライセンスの下で利用可能です。詳細はLICENSEファイルを参照してください。

ーーー
更新のためのメモ