#!/usr/bin/env python3
"""
Obsidian Web Clipper Sync
Obsidian Web Clipperで取り込まれたファイルをデイリーノートにリンクする機能
"""
import os
import datetime
import re
import pytz
from pathlib import Path
from dotenv import load_dotenv
from daily_note_utils import WebDAVClient, DailyNoteManager, LinkSectionManager

# Load environment variables from .env file if it exists
load_dotenv()

# タイムゾーンの設定
JST = pytz.timezone('Asia/Tokyo')

def _require_webdav_env():
    username = os.environ.get("WEBDAV_USERNAME") or os.environ.get("WEBDAV_LOGIN")
    password = os.environ.get("WEBDAV_PASSWORD")
    url = os.environ.get("WEBDAV_URL") or os.environ.get("WEBDAV_HOSTNAME", "")
    obsidian_path = os.environ.get("OBSIDIAN_PATH")
    missing = []
    if not username:
        missing.append("WEBDAV_USERNAME or WEBDAV_LOGIN")
    if not password:
        missing.append("WEBDAV_PASSWORD")
    if not url:
        missing.append("WEBDAV_URL (旧WEBDAV_HOSTNAME)")
    if not obsidian_path:
        missing.append("OBSIDIAN_PATH")
    if missing:
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
    return obsidian_path

def get_last_web_clipper_sync_time():
    """最後のWeb Clipper同期時刻を取得（日本時間）
    
    Returns:
        datetime: 最後の同期時刻（JSTタイムゾーン付き）
                ・ファイルが存在しないか空の場合は、1週間前の日時を返す
                ・ファイルが存在し中身がある場合は、前日の日時を返す（2回目以降の実行時）
    """
    try:
        # 環境変数で同期日数が指定されている場合
        sync_days_back_str = os.environ.get("SYNC_DAYS_BACK") or None
        sync_days_back = None
        if sync_days_back_str:
            try:
                sync_days_back = int(sync_days_back_str)
                if sync_days_back <= 0:
                    print(f"[WARNING] SYNC_DAYS_BACK must be positive, ignoring: {sync_days_back}")
                    sync_days_back = None
            except ValueError:
                print(f"[WARNING] Invalid SYNC_DAYS_BACK value, ignoring: {sync_days_back_str}")
                sync_days_back = None
        
        if sync_days_back is not None:
            # 今日を含めて過去N日分なので、今日から(sync_days_back-1)日前の00:00:00を返す
            days_back = sync_days_back - 1
            target_date = datetime.datetime.now(JST) - datetime.timedelta(days=days_back)
            target_date = target_date.replace(hour=0, minute=0, second=0, microsecond=0)
            print(f"[DEBUG] SYNC_DAYS_BACK={sync_days_back} is set for Web Clipper, using {days_back} days ago datetime: {target_date}")
            return target_date
        
        # 既存の動作（環境変数未設定時）
        # ファイルの存在チェック
        suffix = os.getenv('SYNC_PROFILE_SUFFIX', '')
        filename = f"last_web_clipper_sync{suffix}.md" if suffix else 'last_web_clipper_sync.md'
        file_exists = os.path.exists(filename)
        
        if file_exists:
            with open(filename, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                
                # ファイルが存在して中身がある場合（2回目以降の実行）
                if content:
                    print(f"[DEBUG] {filename} exists with content, using yesterday datetime")
                    # 前日の00:00:00を返す（当日と前日の2日間を処理するため）
                    yesterday = datetime.datetime.now(JST) - datetime.timedelta(days=1)
                    yesterday = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
                    return yesterday
                else:
                    print(f"[DEBUG] {filename} is empty, using 1 week ago datetime")
                    # 空の場合は1週間前を返す（初回実行時）
                    one_week_ago = datetime.datetime.now(JST) - datetime.timedelta(days=7)
                    return one_week_ago
        else:
            print(f"[DEBUG] {filename} not found, using 1 week ago datetime")
            # ファイルが存在しない場合は1週間前を返す（初回実行時）
            one_week_ago = datetime.datetime.now(JST) - datetime.timedelta(days=7)
            return one_week_ago
                    
    except Exception as e:
        suffix = os.getenv(\'SYNC_PROFILE_SUFFIX\', \')
        filename = f"last_web_clipper_sync{suffix}.md" if suffix else \'last_web_clipper_sync.md\'
        print(f"[WARNING] Error reading {filename}: {e}, using 1 week ago datetime")
        one_week_ago = datetime.datetime.now(JST) - datetime.timedelta(days=7)
        return one_week_ago

def save_web_clipper_sync_time():
    """Web Clipper同期時刻を保存（日本時間）
    
    現在の日本時刻をlast_web_clipper_sync.mdに保存します。
    ファイルが存在しない場合は新規作成します。
    """
    # 現在時刻を日本時間で取得
    sync_time = datetime.datetime.now(JST)
    suffix = os.getenv('SYNC_PROFILE_SUFFIX', '')
    filename = f"last_web_clipper_sync{suffix}.md" if suffix else 'last_web_clipper_sync.md'
    with open(filename, 'w', encoding='utf-8') as f:
        # ISO形式で保存（例: 2025-06-08T20:34:55+09:00）
        iso_format = sync_time.isoformat()
        f.write(iso_format)
    print(f"[DEBUG] Saved Web Clipper sync time (JST) to {filename}: {iso_format}")

def is_web_clipper_file(filename):
    """ファイル名からWeb Clipperファイルかどうかを判定
    
    Obsidian Web Clipperで作成されたファイルは通常以下の特徴があります：
    - ファイル名にURLやタイトルが含まれる
    - 作成日時が最近である
    - フロントマターにWeb Clipper特有の情報が含まれる
    
    Args:
        filename: ファイル名
        
    Returns:
        bool: Web Clipperファイルかどうか
    """
    # Web Clipperファイルの特徴的なパターンをチェック
    web_clipper_patterns = [
        r'^https?://',  # URLで始まるファイル名
        r'^www\.',      # www.で始まるファイル名
        r'^[A-Za-z0-9\-_]+\.(com|org|net|jp|co\.jp)',  # ドメイン名を含む
        r'^[A-Za-z0-9\-_]+_[0-9]{4}-[0-9]{2}-[0-9]{2}',  # タイトル_日付形式
        r'\.jp：',      # 日本語ドメイン（ASCII.jp：など）
        r'\.com：',     # 日本語ドメイン（example.com：など）
        r'\.net：',     # 日本語ドメイン（example.net：など）
        r'\.org：',     # 日本語ドメイン（example.org：など）
        r'^[A-Za-z0-9\-_]+\.(com|org|net|jp|co\.jp)：',  # 日本語ドメイン（コロン付き）
        r'Forbes',     # Forbes JAPANなどのサイト名
        r'ナゾロジー',  # ナゾロジーサイト
        r'ASCII',      # ASCII.jpサイト
        r'パナマ',      # 記事タイトルに含まれるキーワード
        r'つるの剛士',  # 記事タイトルに含まれるキーワード
        r'スマホde',    # 記事タイトルに含まれるキーワード
        r'科学が教える', # 記事タイトルに含まれるキーワード
        r'合同会社',    # 記事タイトルに含まれるキーワード
    ]
    
    for pattern in web_clipper_patterns:
        if re.search(pattern, filename):
            return True
    
    return False

def extract_web_clipper_info(content):
    """Web Clipperファイルの内容から情報を抽出
    
    Args:
        content: ファイルの内容
        
    Returns:
        dict: 抽出された情報（title, url, created_date等）
    """
    info = {
        'title': None,
        'url': None,
        'created_date': None,
        'is_web_clipper': False
    }
    
    # フロントマターから情報を抽出
    if content.startswith('---'):
        try:
            # フロントマターの終了位置を探す
            end_pos = content.find('---', 3)
            if end_pos != -1:
                frontmatter = content[3:end_pos]
                
                # titleを抽出
                title_match = re.search(r'title:\s*(.+)', frontmatter)
                if title_match:
                    info['title'] = title_match.group(1).strip().strip('"\'')
                
                # urlを抽出
                url_match = re.search(r'url:\s*(.+)', frontmatter)
                if url_match:
                    info['url'] = url_match.group(1).strip().strip('"\'')
                
                # sourceを抽出（urlがない場合）
                if not info['url']:
                    source_match = re.search(r'source:\s*(.+)', frontmatter)
                    if source_match:
                        info['url'] = source_match.group(1).strip().strip('"\'')
                
                # created_dateを抽出
                created_match = re.search(r'created:\s*(.+)', frontmatter)
                if created_match:
                    created_str = created_match.group(1).strip().strip('"\'')
                    try:
                        # 複数の日付フォーマットを試す
                        date_formats = [
                            "%Y-%m-%d %H:%M:%S",
                            "%Y-%m-%d",
                            "%Y/%m/%d %H:%M:%S",
                            "%Y/%m/%d",
                        ]
                        
                        for fmt in date_formats:
                            try:
                                parsed_date = datetime.datetime.strptime(created_str, fmt)
                                # JSTタイムゾーンを付与
                                info['created_date'] = JST.localize(parsed_date)
                                break
                            except ValueError:
                                continue
                    except Exception as e:
                        print(f"[DEBUG] Error parsing created date: {e}")
                
                # dateを抽出（createdがない場合）
                if not info['created_date']:
                    date_match = re.search(r'date:\s*(.+)', frontmatter)
                    if date_match:
                        date_str = date_match.group(1).strip().strip('"\'')
                        try:
                            # 複数の日付フォーマットを試す
                            date_formats = [
                                "%Y-%m-%d %H:%M:%S",
                                "%Y-%m-%d",
                                "%Y/%m/%d %H:%M:%S",
                                "%Y/%m/%d",
                            ]
                            
                            for fmt in date_formats:
                                try:
                                    parsed_date = datetime.datetime.strptime(date_str, fmt)
                                    # JSTタイムゾーンを付与
                                    info['created_date'] = JST.localize(parsed_date)
                                    break
                                except ValueError:
                                    continue
                        except Exception as e:
                            print(f"[DEBUG] Error parsing date: {e}")
                
                # Web Clipper特有の情報をチェック
                if info['url'] and ('http' in info['url'] or 'www.' in info['url']):
                    info['is_web_clipper'] = True
                elif 'Obsidian Clippings' in frontmatter:
                    info['is_web_clipper'] = True
                elif 'clippings' in frontmatter.lower():
                    info['is_web_clipper'] = True
                    
        except Exception as e:
            print(f"[DEBUG] Error parsing frontmatter: {e}")
    
    return info

def get_web_clipper_files(webdav_client, last_sync_time, obsidian_path):
    """Web Clipperファイルを取得
    
    Args:
        webdav_client: WebDAVクライアント
        last_sync_time: 最後の同期時刻
        
    Returns:
        list: Web Clipperファイルのリスト
    """
    web_clipper_files = []
    
    try:
        # Obsidianパス内のすべてのMarkdownファイルを再帰的に取得
        all_files = webdav_client.list_files_recursive(obsidian_path)
        print(f"[DEBUG] Found {len(all_files)} markdown files in Obsidian path")
        
        for file_path in all_files:
            filename = os.path.basename(file_path)
            
            # Web Clipperファイルかどうかを判定
            if is_web_clipper_file(filename):
                print(f"[DEBUG] Potential Web Clipper file: {filename}")
                
                # ファイルの内容を取得
                try:
                    temp_path = "temp_web_clipper_file.md"
                    full_path = f"{obsidian_path}/{file_path}" if not obsidian_path.endswith('/') else f"{obsidian_path}{file_path}"
                    webdav_client.download_file(full_path, temp_path)
                    
                    with open(temp_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    os.remove(temp_path)
                    
                    # Web Clipper情報を抽出
                    info = extract_web_clipper_info(content)
                    
                    if info['is_web_clipper'] and info['created_date']:
                        # 作成日時が最後の同期時刻より新しいかチェック
                        if info['created_date'] > last_sync_time:
                            web_clipper_files.append({
                                'file_path': file_path,
                                'filename': filename,
                                'info': info
                            })
                            print(f"[DEBUG] Added Web Clipper file: {filename} (created: {info['created_date']})")
                        else:
                            print(f"[DEBUG] Skipping old Web Clipper file: {filename} (created: {info['created_date']})")
                    else:
                        print(f"[DEBUG] Not a Web Clipper file or missing date: {filename}")
                        
                except Exception as e:
                    print(f"[DEBUG] Error processing file {filename}: {e}")
                    continue
    
    except Exception as e:
        print(f"[DEBUG] Error listing files: {e}")
    
    return web_clipper_files

def add_web_clipper_link_to_daily_note(webdav_client, title, filename, create_date):
    """Web Clipperファイルをデイリーノートにリンクとして追加
    
    Args:
        webdav_client: WebDAVクライアント
        title: 記事のタイトル
        filename: ファイル名
        create_date: 作成日時
    """
    daily_note_manager = DailyNoteManager(webdav_client)
    
    # 作成日時のデイリーノートパスを取得
    daily_note_path = daily_note_manager.get_daily_note_path(create_date)
    content = daily_note_manager.read_daily_note(daily_note_path)
    
    if content is None:
        # デイリーノートが存在しない場合は新規作成
        content = daily_note_manager.create_new_daily_note_content(create_date)
    
    # 内部リンクを作成（ファイル名から拡張子を除去）
    link_title = filename.replace('.md', '')
    new_link = f"- [[{link_title}]]"
    
    # 既存のリンクをチェック
    if new_link in content:
        print(f"[DEBUG] Web Clipperリンクが既に存在するためスキップ: {new_link}")
        return
    
    # リンクをセクションに追加
    new_content, modified = LinkSectionManager.add_link_to_section(content, new_link)
    
    if modified:
        # デイリーノートを更新
        daily_note_manager.update_daily_note(daily_note_path, new_content)
        print(f"[DEBUG] Web Clipperリンクを追加: {new_link}")

def main():
    """メイン関数
    
    処理の流れ:
    1. 最後のWeb Clipper同期時刻を取得
    2. WebDAVクライアントを初期化
    3. Obsidianパス内のWeb Clipperファイルを検索
    4. 新しいWeb Clipperファイルをデイリーノートにリンク
    5. 同期時刻を更新
    """
    print("Starting Obsidian Web Clipper sync...")
    
    # 必須環境変数の検証（現在のセット）
    obsidian_path = _require_webdav_env()

    # 最後の同期時刻を取得（日本時間）
    last_sync = get_last_web_clipper_sync_time()
    print(f"[DEBUG] Last Web Clipper sync time (JST): {last_sync}")
    
    # デバッグ用に現在時刻を表示
    current_time_jst = datetime.datetime.now(JST)
    print(f"[DEBUG] Current time (JST): {current_time_jst}")
    
    # WebDAVクライアントを初期化
    webdav_client = WebDAVClient()
    
    # Web Clipperファイルを取得
    web_clipper_files = get_web_clipper_files(webdav_client, last_sync, obsidian_path)
    print(f"[DEBUG] Found {len(web_clipper_files)} new Web Clipper files")
    
    # 各Web Clipperファイルを処理
    processed_count = 0
    for file_info in web_clipper_files:
        try:
            title = file_info['info']['title'] or file_info['filename']
            filename = file_info['filename']
            create_date = file_info['info']['created_date']
            
            print(f"[DEBUG] Processing Web Clipper file: {title}")
            
            # デイリーノートにリンクを追加
            add_web_clipper_link_to_daily_note(webdav_client, title, filename, create_date)
            processed_count += 1
            
        except Exception as e:
            print(f"[ERROR] Error processing Web Clipper file {file_info['filename']}: {e}")
            continue
    
    # 同期時刻を保存
    save_web_clipper_sync_time()
    
    print(f"Web Clipper sync completed successfully!")
    print(f"Processed: {processed_count} files")
    
    return 0

if __name__ == "__main__":
    main()

