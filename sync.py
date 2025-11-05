#!/usr/bin/env python3
import os
import requests
import json
import datetime
import re
import hashlib
import unicodedata
from pathlib import Path
import webdav3.client as wc
import nltk
from newspaper import Article
import time
import pytz
from dotenv import load_dotenv
from daily_note_utils import WebDAVClient, DailyNoteManager, LinkSectionManager
from web_clipper_sync import main as web_clipper_main

# Load environment variables from .env file if it exists
load_dotenv()

# タイムゾーンの設定
JST = pytz.timezone('Asia/Tokyo')
UTC = pytz.utc

# NLTKのデータをダウンロード
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

def load_config_with_suffix(suffix: str):
    """サフィックス付き（"", "_2".."_5"）の環境変数から設定を読み込む
    
    すべてのプロファイルで同じロジックを使用します。
    suffix=""の場合はサフィックス無しの環境変数を読み込み、
    suffix="_2"〜"_5"の場合はサフィックス付きの環境変数を読み込みます。
    """
    # すべてのプロファイルで統一的な処理: サフィックスを動的に使用
    env_key = lambda base: f"{base}{suffix}" if suffix else base
    
    # 基本的な環境変数を読み込み（全てのプロファイルで同じ処理）
    token = os.environ.get(env_key("RAINDROP_TOKEN")) or ""
    webdav_username = os.environ.get(env_key("WEBDAV_USERNAME")) or os.environ.get(env_key("WEBDAV_LOGIN")) or ""
    webdav_password = os.environ.get(env_key("WEBDAV_PASSWORD")) or ""
    webdav_url = os.environ.get(env_key("WEBDAV_URL")) or os.environ.get(env_key("WEBDAV_HOSTNAME")) or ""
    obsidian_path = os.environ.get(env_key("OBSIDIAN_PATH")) or ""
    collection_id = os.environ.get(env_key("COLLECTION_ID")) or ""
    
    # オプション設定: サフィックス付きが無い場合はサフィックス無しにフォールバック
    link_section_heading = os.environ.get(env_key("LINK_SECTION_HEADING")) or os.environ.get("LINK_SECTION_HEADING") or "### 📎 関連リンク・引用・リファレンス"
    daily_note_path = os.environ.get(env_key("DAILY_NOTE_PATH")) or os.environ.get("DAILY_NOTE_PATH") or "my_obsidian/🔒️Private/📅Daily Note/"

    # 同期日数の設定（環境変数から読み込み、未設定の場合はNone）
    sync_days_back_str = os.environ.get(env_key("SYNC_DAYS_BACK")) or os.environ.get("SYNC_DAYS_BACK") or None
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

        return {
        "suffix": suffix,
        "raindrop_token": token.strip(),
        "webdav_username": webdav_username.strip(),
        "webdav_password": webdav_password.strip(),
        "webdav_url": webdav_url.strip(),
        "obsidian_path": obsidian_path.strip(),
        "link_section_heading": link_section_heading.strip(),
        "daily_note_path": daily_note_path.strip(),
        "collection_id": collection_id.strip(),
        "sync_days_back": sync_days_back,
    }

RAINDROP_API_URL = "https://api.raindrop.io/rest/v1"

def build_webdav_client(webdav_url: str, username: str, password: str):
    options = {
        'webdav_hostname': webdav_url,
        'webdav_login': username,
        'webdav_password': password,
        'webdav_timeout': 30
    }
    return wc.Client(options)

def get_article_content(url):
    """記事の本文を取得する（デバッグ情報付き）"""
    print(f"[DEBUG] 記事本文取得開始: {url}")
    try:
        article = Article(url, language='ja')
        article.download()
        article.parse()
        text = article.text
        if text:
            preview = text[:100].replace('\n', ' ')
            print(f"[DEBUG] 本文取得成功: {url} (先頭100文字) → {preview}...")
        else:
            print(f"[DEBUG] 本文が空: {url}")
        return text
    except Exception as e:
        print(f"[DEBUG] 本文取得失敗: {url}")
        print(f"[DEBUG] エラー: {str(e)}")
        return None

def get_raindrop_collections(token: str):
    """Get all collections from Raindrop"""
    headers = {"Authorization": f"Bearer {token}"}
    print("[DEBUG] Fetching Raindrop collections...")
    response = requests.get(f"{RAINDROP_API_URL}/collections", headers=headers)
    response.raise_for_status()
    collections = response.json()["items"]
    print(f"[DEBUG] Found collections: {[c['title'] for c in collections]}")
    return collections

def get_raindrops_from_collection(collection_id, token: str):
    """Get all bookmarks from a specific collection"""
    headers = {"Authorization": f"Bearer {token}"}
    all_raindrops = []
    page = 0
    
    while True:
        print(f"[DEBUG] Fetching bookmarks from collection {collection_id} (page {page})...")
        response = requests.get(
            f"{RAINDROP_API_URL}/raindrops/{collection_id}",
            params={
                "page": page,
                "perpage": 50,
                "content": "true"  # 記事の本文を取得するためのパラメータ
            },
            headers=headers
        )
        response.raise_for_status()
        data = response.json()
        items = data["items"]
        
        if not items:
            break
            
        all_raindrops.extend(items)
        print(f"[DEBUG] Retrieved {len(items)} bookmarks on page {page}")
        page += 1
        
        if len(all_raindrops) >= data["count"]:
            break
            
    print(f"[DEBUG] Total bookmarks retrieved: {len(all_raindrops)}")
    return all_raindrops

def sanitize_filename(filename, max_length=150):
    """ファイル名からWebDAVで使えない文字のみを除去（最小限のサニタイズ）
    
    Args:
        filename: 元のファイル名
        max_length: 最大長（デフォルト150文字）。URLエンコード後のパス全体を考慮
    """
    # WebDAVで使えない基本的な禁止文字のみを除去
    filename = re.sub(r'[\\/:*?"<>|]', '_', filename)
    
    # 絵文字のみを除去（WebDAVサーバーが拒否する可能性があるため）
    # 絵文字の範囲: U+1F600-U+1F64F, U+1F300-U+1F5FF, U+1F680-U+1F6FF, U+1F1E0-U+1F1FF, U+2600-U+26FF, U+2700-U+27BF
    filename = re.sub(r'[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F1E0-\U0001F1FF\U00002600-\U000026FF\U00002700-\U000027BF]', '', filename)
    
    # 全角括弧を除去（WebDAVサーバーが拒否する可能性があるため）
    filename = re.sub(r'[「」『』（）]', '', filename)
    
    # 連続するアンダースコアを単一に
    filename = re.sub(r'_+', '_', filename)
    
    # 先頭と末尾のアンダースコアを除去
    filename = filename.strip('_')
    
    # 空文字列の場合はデフォルト名を使用
    if not filename:
        filename = 'untitled_article'
    
    # ファイル名の長さを制限（情報を最大限保持）
    if len(filename) > max_length:
        # 後ろから削るのではなく、中間部分を削って先頭情報を保持
        # 先頭80文字 + "..." + 末尾部分（残り可能な文字数 - 3）
        if max_length > 85:
            prefix_len = 80
            suffix_len = max_length - prefix_len - 3  # 3は"..."の長さ
            filename = filename[:prefix_len] + "..." + filename[-(suffix_len):]
        else:
            # 非常に短い場合は後ろから削る
            filename = filename[:max_length]
    
    return filename

def get_safe_filename_with_path_length_check(filename, obsidian_path, max_url_encoded_length=2000):
    """ファイル名をサニタイズし、URLエンコード後のパス全体の長さを考慮
    
    Args:
        filename: 元のファイル名
        obsidian_path: Obsidianパス（例: "my_obsidian/YourVault/📎Clippings/"）
        max_url_encoded_length: URLエンコード後の最大長（デフォルト2000文字）
    
    Returns:
        サニタイズされたファイル名
    """
    from urllib.parse import quote
    
    # まず標準的な長さでサニタイズ
    safe_filename = sanitize_filename(filename, max_length=150)
    
    # パス全体を作成してURLエンコード後の長さを確認
    full_path = f"{obsidian_path}{safe_filename}.md"
    encoded_path = quote(full_path, safe='/')
    
    # URLエンコード後の長さが制限を超える場合、ファイル名を短縮
    if len(encoded_path) > max_url_encoded_length:
        # どのくらい短縮する必要があるか計算
        base_path_encoded = quote(f"{obsidian_path}", safe='/')
        base_length = len(base_path_encoded) + len(".md") + 3  # ".md"とエンコードオーバーヘッド
        available_length = max_url_encoded_length - base_length - 50  # 余裕を持たせる
        
        # ファイル名をさらに短縮（先頭情報を保持）
        if available_length > 50:
            safe_filename = sanitize_filename(filename, max_length=max(50, available_length))
        else:
            safe_filename = sanitize_filename(filename, max_length=50)
        
        # 再確認
        full_path = f"{obsidian_path}{safe_filename}.md"
        encoded_path = quote(full_path, safe='/')
        if len(encoded_path) > max_url_encoded_length:
            # それでも長い場合は、さらに短縮（最小限の情報のみ）
            safe_filename = safe_filename[:30] + "..."
    
    # 最後にバイト長ベースで上限を保証（ファイル名255バイト制限対策）
    def _cap_bytes(name: str, max_bytes: int = 200) -> str:
        # NFKC正規化と危険文字の最小除去
        normalized = unicodedata.normalize("NFKC", name)
        cleaned = re.sub(r'[\\/:*?"<>|\n\r\t]', ' ', normalized).strip()
        cleaned = re.sub(r'\s+', ' ', cleaned)

        encoded = cleaned.encode('utf-8')
        if len(encoded) <= max_bytes:
            return cleaned

        # 重複回避の短いハッシュを付与
        suffix = "_" + hashlib.sha1(encoded).hexdigest()[:6]
        suffix_bytes = suffix.encode('utf-8')
        room = max(0, max_bytes - len(suffix_bytes))
        trimmed = encoded[:room]
        safe_head = trimmed.decode('utf-8', errors='ignore')
        return safe_head + suffix

    # temp_ プレフィクスや .md 拡張子を考慮して余裕を持った上限にする
    safe_filename = _cap_bytes(safe_filename, max_bytes=200)
    return safe_filename

def raindrop_to_markdown(raindrop):
    """RaindropのブックマークをMarkdown形式に変換"""
    # タイトルを取得（タイトルがない場合はURLを使用）
    title = raindrop.get('title', raindrop.get('link', 'Untitled'))
    
    # メタデータを取得
    created = datetime.datetime.fromisoformat(raindrop.get('created', '').replace('Z', '+00:00'))
    excerpt = raindrop.get('excerpt', '')
    tags = raindrop.get('tags', [])
    note = raindrop.get('note', '')
    
    # 記事本文を取得
    content = get_article_content(raindrop.get('link', ''))
    
    # Markdownを構築
    markdown = f"""---
title: {title}
date: {created.strftime('%Y-%m-%d %H:%M:%S')}
url: {raindrop.get('link', '')}
tags: {', '.join(tags) if tags else ''}
---

# {title}

{excerpt if excerpt else ''}

{note if note else ''}

## 記事本文

{content if content else '記事本文の取得に失敗しました。'}

---
*このノートはRaindropから自動的に同期されました。*
"""
    return markdown


def ensure_webdav_directory(client, remote_path):
    """Ensure the WebDAV directory exists, create if it doesn't"""
    # Remove leading slash if present
    remote_path = remote_path.lstrip('/')
    
    # Split path into components
    path_parts = remote_path.split('/')
    current_path = ""
    
    # Create each directory in the path
    for part in path_parts:
        if part:
            current_path += f"/{part}"
            if not client.check(current_path):
                print(f"Creating directory: {current_path}")
                client.mkdir(current_path)

def upload_to_webdav(content, filename, obsidian_path: str, client):
    """WebDAVにファイルをアップロード"""
    # ファイル名をサニタイズ（URLエンコード後のパス全体の長さを考慮）
    safe_filename = get_safe_filename_with_path_length_check(filename, obsidian_path, max_url_encoded_length=2000)
    # temp_ を付けても255バイト以内に収まるよう再確認
    def _cap_bytes_for_temp(name: str, max_bytes: int = 200) -> str:
        encoded = name.encode('utf-8')
        if len(encoded) <= max_bytes:
            return name
        suffix = "_" + hashlib.sha1(encoded).hexdigest()[:6]
        room = max(0, max_bytes - len(suffix.encode('utf-8')))
        trimmed = encoded[:room]
        head = trimmed.decode('utf-8', errors='ignore')
        return head + suffix

    safe_filename = _cap_bytes_for_temp(safe_filename, max_bytes=200)
    temp_path = f"temp_{safe_filename}"
    
    # ファイル名に.md拡張子を追加
    if not safe_filename.endswith('.md'):
        safe_filename = f"{safe_filename}.md"
    
    # 一時ファイルに書き込み
    with open(temp_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    # WebDAVにアップロード
    remote_path = f"{obsidian_path}{safe_filename}"
    client.upload_sync(local_path=temp_path, remote_path=remote_path)
    
    # 一時ファイルを削除
    os.remove(temp_path)

def get_daily_note_path(date=None):
    """指定された日付のデイリーノートのパスを取得
    
    Args:
        date: 日付。Noneの場合は今日の日付を使用。
    """
    if date is None:
        date = datetime.datetime.now()
    
    # 曜日の日本語表記を取得
    weekday_ja = ['月', '火', '水', '木', '金', '土', '日'][date.weekday()]
    # ファイル名を生成（例：📅2024-03-21(木)）
    base = os.getenv("DAILY_NOTE_PATH", "my_obsidian/🔒️Private/📅Daily Note/")
    filename = f"📅{date.strftime('%Y-%m-%d')}({weekday_ja})"
    return f"{base}{filename}.md"

def read_daily_note(client, path):
    """デイリーノートの内容を読み込む"""
    try:
        temp_path = "temp_daily_note_read.md"
        client.download_sync(remote_path=path, local_path=temp_path)
        with open(temp_path, 'r', encoding='utf-8') as f:
            content = f.read()
        os.remove(temp_path)
        return content
    except Exception as e:
        print(f"[DEBUG] デイリーノートの読み込みに失敗: {str(e)}")
        return None

def update_daily_note(client, path, content):
    """デイリーノートを更新"""
    try:
        # 親ディレクトリを作成（存在しない場合）
        parent = "/".join(path.split("/")[:-1])
        if parent:
            ensure_webdav_directory(client, parent)
        temp_path = "temp_daily_note.md"
        with open(temp_path, 'w', encoding='utf-8') as f:
            f.write(content)
        client.upload_sync(local_path=temp_path, remote_path=path)
        os.remove(temp_path)
    except Exception as e:
        print(f"[DEBUG] デイリーノートの更新に失敗: {str(e)}")

def add_link_to_daily_note(client, title, filename, create_date=None):
    """デイリーノートに内部リンクを追加（セクション範囲内に限定）
    
    Args:
        client: WebDAVクライアント
        title: 記事のタイトル
        filename: 記事のファイル名（200文字制限が適用されたもの）
        create_date: 記事の作成日時。Noneの場合は今日の日付を使用。
    """
    # ラッパークライアントを作成
    webdav_wrapper = type('WebDAVWrapper', (), {
        'download_file': lambda self, remote, local: client.download_sync(remote_path=remote, local_path=local),
        'upload_file': lambda self, local, remote: client.upload_sync(local_path=local, remote_path=remote),
        'check_exists': lambda self, path: client.check(path),
        'ensure_directory': lambda self, path: client.mkdir(path) if not client.check(path) else None
    })()
    
    daily_note_manager = DailyNoteManager(webdav_wrapper)
    
    # 記事の作成日時が指定されていればその日のデイリーノートを使用
    daily_note_path = daily_note_manager.get_daily_note_path(create_date)
    content = daily_note_manager.read_daily_note(daily_note_path)
    
    if content is None:
        # デイリーノートが存在しない場合は新規作成
        note_date = create_date if create_date else datetime.datetime.now()
        content = daily_note_manager.create_new_daily_note_content(note_date)
    
    # 内部リンクを追加（filenameは既に200文字制限が適用されている）
    new_link = f"- [[{filename}]]"
    
    # 既存のリンクをチェック
    if new_link in content:
        print(f"[DEBUG] 内部リンクが既に存在するためスキップ: {new_link}")
        return
    
    # リンクをセクションに追加
    new_content, modified = LinkSectionManager.add_link_to_section(content, new_link)
    
    if modified:
        # デイリーノートを更新
        daily_note_manager.update_daily_note(daily_note_path, new_content)
        print(f"[DEBUG] 内部リンクを追加: {new_link}")

def get_last_sync_time(profile_suffix: str = "", sync_days_back: int = None):
    """最後の同期時刻を取得（日本時間）
    
    Returns:
        datetime: 最後の同期時刻（JSTタイムゾーン付き）
                ・ファイルが存在しないか空の場合は、1週間前の日時を返す
                ・ファイルが存在し中身がある場合は、前日の日時を返す（2回目以降の実行時）
    """
    try:
        # 環境変数で同期日数が指定されている場合
        if sync_days_back is not None:
            # 今日を含めて過去N日分なので、今日から(sync_days_back-1)日前の00:00:00を返す
            days_back = sync_days_back - 1
            target_date = datetime.datetime.now(JST) - datetime.timedelta(days=days_back)
            target_date = target_date.replace(hour=0, minute=0, second=0, microsecond=0)
            print(f"[DEBUG] SYNC_DAYS_BACK={sync_days_back} is set, using {days_back} days ago datetime: {target_date}")
            return target_date
        
        # 既存の動作（環境変数未設定時）
        # ファイルの存在チェック
        filename = f"last_sync{profile_suffix}.md" if profile_suffix else 'last_sync.md'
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
        filename = f"last_sync{profile_suffix}.md" if profile_suffix else \'last_sync.md\'
        print(f"[WARNING] Error reading {filename}: {e}, using 1 week ago datetime")
        one_week_ago = datetime.datetime.now(JST) - datetime.timedelta(days=7)
        return one_week_ago

def save_sync_time(profile_suffix: str = ""):
    """同期時刻を保存（日本時間）
    
    現在の日本時刻をlast_sync.mdに保存します。
    ファイルが存在しない場合は新規作成します。
    """
    # 現在時刻を日本時間で取得
    sync_time = datetime.datetime.now(JST)
    filename = f"last_sync{profile_suffix}.md" if profile_suffix else 'last_sync.md'
    with open(filename, 'w', encoding='utf-8') as f:
        # ISO形式で保存（例: 2025-06-08T20:34:55+09:00）
        iso_format = sync_time.isoformat()
        f.write(iso_format)
    print(f"[DEBUG] Saved sync time (JST) to {filename}: {iso_format}")

def clean_daily_notes_links(webdav, profile_suffix: str = ""):
    """デイリーノートからRaindrop記事へのリンクを削除
    
    初回実行時: 直近1週間のデイリーノートを処理
    2回目以降: 当日と前日の2日間のデイリーノートのみを処理
    
    Args:
        webdav: WebDAVクライアント
        profile_suffix: プロファイルサフィックス（""、"_2"など）
    """
    filename = f"last_sync{profile_suffix}.md" if profile_suffix else 'last_sync.md'
    # last_sync{profile_suffix}.mdの存在チェック
    is_first_run = not os.path.exists(filename) or os.path.getsize(filename) == 0
    
    # 日数を決定（初回は7日間、2回目以降は2日間）
    days_to_clean = 7 if is_first_run else 2
    period_text = "past week" if is_first_run else "past 2 days"
    
    print(f"Cleaning Raindrop links from daily notes for the {period_text}...")
    
    # 処理対象の日付リスト
    today = datetime.datetime.now(JST)
    dates = [today - datetime.timedelta(days=i) for i in range(days_to_clean)]  # 今日含む日間
    
    for date in dates:
        # デイリーノートのパスを取得
        daily_note_path = get_daily_note_path(date)
        print(f"Checking daily note: {daily_note_path}")
        
        try:
            # ノートの内容を取得
            content = read_daily_note(webdav, daily_note_path)
            if content is None:
                print(f"Daily note does not exist: {daily_note_path}")
                continue
            
            # Raindropリンクを削除する
            new_content, modified = LinkSectionManager.clear_section_content(content)
            
            if modified:
                print(f"Found and cleared link section in {daily_note_path}")
                print(f"Updating daily note: {daily_note_path}")
                update_daily_note(webdav, daily_note_path, new_content)
            else:
                print(f"No link section found in {daily_note_path}")
        
        except Exception as e:
            print(f"Error cleaning links from {daily_note_path}: {e}")


def run_sync_for_config(cfg: dict):
    profile_name = cfg['suffix'] or 'default'
    print(f"Starting Raindrop to Obsidian sync for profile '{profile_name}'...")
    
    # デバッグ: 読み込んだ設定値を表示（パスワード以外）
    print(f"[DEBUG] Profile '{profile_name}' configuration:")
    print(f"  RAINDROP_TOKEN: {'*' * min(len(cfg['raindrop_token']), 10) if cfg['raindrop_token'] else '(empty)'}")
    print(f"  WEBDAV_URL: {cfg['webdav_url'] or '(empty)'}")
    print(f"  WEBDAV_USERNAME: {cfg['webdav_username'] or '(empty)'}")
    print(f"  WEBDAV_PASSWORD: {'*' * min(len(cfg['webdav_password']), 10) if cfg['webdav_password'] else '(empty)'}")
    print(f"  OBSIDIAN_PATH: {cfg['obsidian_path'] or '(empty)'}")
    print(f"  LINK_SECTION_HEADING: {cfg['link_section_heading']}")
    print(f"  DAILY_NOTE_PATH: {cfg['daily_note_path']}")
    print(f"  COLLECTION_ID: {cfg['collection_id'] or '(not specified, all collections)'}")
    
    if not cfg["raindrop_token"]:
        print(f"[WARNING] RAINDROP_TOKEN is empty for profile '{profile_name}'. Skipping.")
        return 0

    # 必須チェック（WebDAV/Obsidian）
    missing = []
    if not cfg["webdav_username"]:
        missing.append("WEBDAV_USERNAME/WEBDAV_LOGIN")
    if not cfg["webdav_password"]:
        missing.append("WEBDAV_PASSWORD")
    if not cfg["webdav_url"]:
        missing.append("WEBDAV_URL/WEBDAV_HOSTNAME")
    if not cfg["obsidian_path"]:
        missing.append("OBSIDIAN_PATH")
    if missing:
        raise ValueError(f"Missing required environment variables for profile '{profile_name}': {', '.join(missing)}")

    # 実行時に daily_note_utils が参照する環境変数を上書き
    os.environ["LINK_SECTION_HEADING"] = cfg["link_section_heading"]
    os.environ["DAILY_NOTE_PATH"] = cfg["daily_note_path"]
    os.environ["WEBDAV_USERNAME"] = cfg["webdav_username"]
    os.environ["WEBDAV_PASSWORD"] = cfg["webdav_password"]
    os.environ["WEBDAV_URL"] = cfg["webdav_url"]
    os.environ["OBSIDIAN_PATH"] = cfg["obsidian_path"]
    os.environ["RAINDROP_TOKEN"] = cfg["raindrop_token"]

    last_sync = get_last_sync_time(cfg["suffix"], cfg["sync_days_back"])
    print(f"[DEBUG] Last sync time (JST): {last_sync}")
    if cfg["sync_days_back"]:
        print(f"[DEBUG] SYNC_DAYS_BACK={cfg['sync_days_back']}: 今日を含めて過去{cfg['sync_days_back']}日分の記事を同期します")
    current_time_jst = datetime.datetime.now(JST)
    print(f"[DEBUG] Current time (JST): {current_time_jst}")

    webdav = build_webdav_client(cfg["webdav_url"], cfg["webdav_username"], cfg["webdav_password"])

    clean_daily_notes_links(webdav, cfg["suffix"])

    temp_dir = Path("./temp_markdown")
    temp_dir.mkdir(exist_ok=True)

    # コレクション選択: 指定があればそのIDのみ、なければ全コレクション
    if cfg["collection_id"]:
        target_collections = [{"title": f"Specified({cfg['collection_id']})", "_id": cfg["collection_id"]}]
        print(f"Processing only specified collection ID: {cfg['collection_id']}")
    else:
        collections = get_raindrop_collections(cfg["raindrop_token"])
        print(f"Found {len(collections)} collections")
        target_collections = collections

    for collection in target_collections:
        collection_name = collection["title"]
        collection_id = collection["_id"]
        print(f"Processing collection: {collection_name} (ID: {collection_id})")

        raindrops = get_raindrops_from_collection(collection_id, cfg["raindrop_token"])
        print(f"Found {len(raindrops)} bookmarks in collection {collection_name}")

        for raindrop in raindrops:
            created = datetime.datetime.fromisoformat(raindrop.get('created', '').replace('Z', '+00:00'))
            if created <= last_sync:
                print(f"[DEBUG] Skipping old bookmark: {raindrop['title']} (created: {created})")
                continue

            title = raindrop["title"]
            print(f"[DEBUG] Processing new bookmark: {title}")
            sanitized_title = sanitize_filename(title)
            # 最終的に使用するファイル名（ローカル一時/アップロード/内部リンクで統一）
            final_filename = get_safe_filename_with_path_length_check(
                sanitized_title,
                cfg["obsidian_path"]
            )

            markdown_content = raindrop_to_markdown(raindrop)

            if "tags" not in raindrop or collection_name.lower() not in [tag.lower() for tag in raindrop.get("tags", [])]:
                if "tags" not in raindrop:
                    raindrop["tags"] = []
                raindrop["tags"].append(collection_name)
                markdown_content = raindrop_to_markdown(raindrop)

            local_file_path = temp_dir / f"{final_filename}.md"
            with open(local_file_path, "w", encoding="utf-8") as f:
                f.write(markdown_content)
            # ディレクトリを確保（パスの先頭の/を除去）
            obsidian_path_clean = cfg["obsidian_path"].lstrip(\'/\')
            ensure_webdav_directory(webdav, obsidian_path_clean)
            upload_to_webdav(markdown_content, final_filename, cfg["obsidian_path"], webdav)
            print(f"Uploaded: {final_filename}.md")

            create_date = created.astimezone(JST)
            print(f"記事の作成日: {create_date.strftime('%Y-%m-%d')}")
            add_link_to_daily_note(webdav, title, final_filename, create_date)
            time.sleep(1)

    save_sync_time(cfg["suffix"])

    print("\n" + "="*50)
    print("Starting Web Clipper sync...")
    print("="*50)
    try:
        # Web Clipper側にもプロファイルサフィックスを伝える
        os.environ["SYNC_PROFILE_SUFFIX"] = cfg["suffix"]
        web_clipper_main()
    except Exception as e:
        print(f"[ERROR] Web Clipper sync failed: {e}")

    print("Sync completed successfully!")
    return 0

def main():
    print("="*60)
    print("Raindrop to Obsidian Multi-Profile Sync")
    print("="*60)
    
    # プロファイル順に実行: default, _2, _3, _4, _5
    suffixes = ["", "_2", "_3", "_4", "_5"]
    profile_names = ["default", "_2", "_3", "_4", "_5"]
    any_run = False
    
    for suffix, profile_name in zip(suffixes, profile_names):
        print(f"\n{'='*60}")
        print(f"[{profile_name}] プロファイル処理開始")
        print(f"{'='*60}")
        
        # 環境変数の読み込み
        cfg = load_config_with_suffix(suffix)
        
        # 詳細なデバッグ出力
        print(f"[{profile_name}] 読み込んだ設定値:")
        print(f"  RAINDROP_TOKEN: {'設定あり (' + '*' * 10 + ')' if cfg['raindrop_token'] else '未設定/空'}")
        print(f"  WEBDAV_URL: {cfg['webdav_url'] or '未設定/空'}")
        print(f"  WEBDAV_USERNAME: {cfg['webdav_username'] or '未設定/空'}")
        print(f"  WEBDAV_PASSWORD: {'設定あり (' + '*' * 10 + ')' if cfg['webdav_password'] else '未設定/空'}")
        print(f"  OBSIDIAN_PATH: {cfg['obsidian_path'] or '未設定/空'}")
        print(f"  COLLECTION_ID: {cfg['collection_id'] or '未指定（全コレクション）'}")
        
        # 各プロファイルの設定状況を確認
        has_token = bool(cfg["raindrop_token"] and cfg["raindrop_token"].strip())
        has_webdav = bool(cfg["webdav_url"] and cfg["webdav_url"].strip() and 
                         cfg["webdav_username"] and cfg["webdav_username"].strip() and 
                         cfg["webdav_password"] and cfg["webdav_password"].strip())
        has_obsidian = bool(cfg["obsidian_path"] and cfg["obsidian_path"].strip())
        
        print(f"[{profile_name}] 設定検証結果:")
        print(f"  RAINDROP_TOKEN: {'✓' if has_token else '✗'}")
        print(f"  WebDAV設定: {'✓' if has_webdav else '✗'}")
        print(f"  Obsidian設定: {'✓' if has_obsidian else '✗'}")
        
        if not has_token:
            print(f"[{profile_name}] ⚠️  RAINDROP_TOKEN{suffix if suffix else ''} が未設定または空のため、このプロファイルをスキップします。")
            continue
        
        if not has_webdav or not has_obsidian:
            print(f"[{profile_name}] ⚠️  WebDAV または Obsidian の設定が不完全です。スキップします。")
            if not has_webdav:
                print(f"[{profile_name}]   不足しているWebDAV設定:")
                if not cfg["webdav_url"] or not cfg["webdav_url"].strip():
                    print(f"[{profile_name}]     - WEBDAV_URL{suffix if suffix else ''}")
                if not cfg["webdav_username"] or not cfg["webdav_username"].strip():
                    print(f"[{profile_name}]     - WEBDAV_USERNAME{suffix if suffix else ''}")
                if not cfg["webdav_password"] or not cfg["webdav_password"].strip():
                    print(f"[{profile_name}]     - WEBDAV_PASSWORD{suffix if suffix else ''}")
            if not has_obsidian:
                print(f"[{profile_name}]   不足しているObsidian設定:")
                print(f"[{profile_name}]     - OBSIDIAN_PATH{suffix if suffix else ''}")
            continue
        
        print(f"[{profile_name}] ✓ プロファイルの設定が確認できました。処理を開始します。")
        any_run = True
        try:
            run_sync_for_config(cfg)
            print(f"[{profile_name}] ✓ 処理が正常に完了しました。")
        except Exception as e:
            print(f"[{profile_name}] ✗ 処理中にエラーが発生しました: {e}")
            import traceback
            traceback.print_exc()
            # エラーが発生しても次のプロファイルの処理を継続

    if not any_run:
        print("\n[WARNING] いずれのプロファイルでも有効な設定が見つかりませんでした。")
        print("  - 少なくとも1つのプロファイルで RAINDROP_TOKEN が設定されている必要があります")
        print("  - 各プロファイルで WebDAV と Obsidian の設定も必要です")
        return 0

    print("\n" + "="*60)
    print("All profiles processed successfully!")
    print("="*60)
    return 0

if __name__ == "__main__":
    main()
