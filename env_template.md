# Raindrop API Token
# Get this from: https://app.raindrop.io/settings/integrations
RAINDROP_TOKEN=your_raindrop_token_here

# WebDAV Configuration
# Your WebDAV server URL
WEBDAV_URL=https://your-webdav-server.com/dav/

# WebDAV Authentication
WEBDAV_USERNAME=your_webdav_username
WEBDAV_PASSWORD=your_webdav_password

# Obsidian Path in WebDAV
# Path to your Obsidian vault in WebDAV storage
OBSIDIAN_PATH=my_obsidian/

# Optional: Alternative environment variable names for compatibility
# WEBDAV_HOSTNAME=https://your-webdav-server.com/dav/
# WEBDAV_LOGIN=your_webdav_username

# Optional: Sync days back
# 今日を含めて直近過去何日分の記事を同期するかを設定します
# 未設定の場合: 初回実行時は過去7日分、2回目以降は前日と当日の2日間分を同期
# 設定例: SYNC_DAYS_BACK=7  # 今日を含めて過去7日分の記事を同期
SYNC_DAYS_BACK=

# Optional: Multi-profile support (_2 to _5)
# Duplicate the following variables with suffixes to run multiple profiles in順次:
# RAINDROP_TOKEN_2=...
# WEBDAV_URL_2=...
# WEBDAV_USERNAME_2=...
# WEBDAV_PASSWORD_2=...
# OBSIDIAN_PATH_2=...
# LINK_SECTION_HEADING_2=### 📎 関連リンク・引用・リファレンス
# DAILY_NOTE_PATH_2=my_obsidian/🔒️Private/📅Daily Note/
# COLLECTION_ID_2=123456   # ← このコレクションIDのみ処理（未設定なら全コレクション）
# SYNC_DAYS_BACK_2=7      # ← プロファイルごとに同期日数を設定可能
#
# 同様に _3, _4, _5 も設定可能。各プロファイルで RAINDROP_TOKEN_* が空の場合はスキップされます。

# Notes:
# - 各プロファイルは既定→_2→_3→_4→_5の順で実行されます。
# - 同期タイムスタンプはプロファイルごとに分離されます（last_sync_2.md等）。
# - Web Clipper同期タイムスタンプも分離されます（last_web_clipper_sync_2.md等）。
# - ファイル名は中間省略＋URLエンコード後パス長考慮で安全に短縮されます（ローカル一時/アップロード/内部リンク名で統一）。
