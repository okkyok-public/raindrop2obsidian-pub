#!/usr/bin/env python3
"""
Daily note utilities for Raindrop to Obsidian sync
Common functions for handling daily note operations
"""
import os
import datetime
import locale
import jpholiday
import re
from webdav3.client import Client
from urllib.parse import urlparse
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
load_dotenv()

# Set Japanese locale for weekday names
try:
    locale.setlocale(locale.LC_TIME, 'ja_JP.UTF-8')
except locale.Error:
    print("Warning: Japanese locale not available. Using default locale.")

def get_link_section_heading():
    """実行時に環境変数から取得するリンクセクション見出し"""
    return os.getenv("LINK_SECTION_HEADING", "### 📎 関連リンク・引用・リファレンス")

def get_daily_note_base_path():
    """実行時に環境変数から取得するデイリーノート基点パス"""
    return os.getenv("DAILY_NOTE_PATH", "my_obsidian/🔒️Private/📅Daily Note/")

class WebDAVClient:
    """WebDAV client wrapper with common operations"""
    
    def __init__(self):
        self.client = self._setup_client()
    
    def _setup_client(self):
        """Set up and return a WebDAV client"""
        webdav_hostname = os.getenv('WEBDAV_HOSTNAME') or os.getenv('WEBDAV_URL')
        webdav_login = os.getenv('WEBDAV_LOGIN') or os.getenv('WEBDAV_USERNAME')
        webdav_password = os.getenv('WEBDAV_PASSWORD')
        
        if not all([webdav_hostname, webdav_login, webdav_password]):
            raise ValueError("Missing required WebDAV environment variables")
        
        options = {
            'webdav_hostname': webdav_hostname,
            'webdav_login': webdav_login,
            'webdav_password': webdav_password,
            'webdav_timeout': 30
        }
        
        return Client(options)
    
    def ensure_directory(self, path):
        """Ensure the directory exists in WebDAV"""
        if not self.client.check(path):
            print(f"Creating directory: {path}")
            self.client.mkdir(path)
    
    def download_file(self, remote_path, local_path):
        """Download file from WebDAV"""
        self.client.download_sync(remote_path=remote_path, local_path=local_path)
    
    def upload_file(self, local_path, remote_path):
        """Upload file to WebDAV"""
        self.client.upload_sync(local_path=local_path, remote_path=remote_path)
    
    def check_exists(self, path):
        """Check if path exists in WebDAV"""
        return self.client.check(path)
    
    def list_files_recursive(self, path):
        """List all markdown files recursively in WebDAV directory"""
        all_files = []
        try:
            items = self.client.list(path)
            for item in items:
                if item.endswith('.md'):
                    all_files.append(item)
                elif not item.endswith('.') and not item.endswith('.md'):  # Skip files with extensions (likely files)
                    # It's a directory, search recursively
                    item_path = f"{path}/{item}" if not path.endswith('/') else f"{path}{item}"
                    try:
                        sub_files = self.list_files_recursive(item_path)
                        all_files.extend([f"{item}/{f}" for f in sub_files])
                    except Exception as e:
                        # Skip directories that can't be accessed
                        print(f"Skipping directory {item_path}: {e}")
                        continue
            return all_files
        except Exception as e:
            print(f"Error listing files recursively in {path}: {e}")
            return []

class DailyNoteManager:
    """Manager for daily note operations"""
    
    def __init__(self, webdav_client):
        self.webdav = webdav_client
    
    def format_note_name(self, date):
        """Format the note name according to the specified convention"""
        ja_weekdays = ['月', '火', '水', '木', '金', '土', '日']
        weekday_ja = ja_weekdays[date.weekday()]
        
        # Check if it's a holiday
        is_holiday = jpholiday.is_holiday(date)
        holiday_name = jpholiday.get_holiday_name(date) if is_holiday else None
        
        # Format the date
        formatted_date = date.strftime('%Y-%m-%d')
        
        # Create the note name
        note_name = f"📅{formatted_date}({weekday_ja})"
        if holiday_name:
            note_name += f" {holiday_name}"
        
        return note_name
    
    def get_daily_note_path(self, date=None):
        """Get the path for the daily note"""
        if date is None:
            date = datetime.datetime.now()
        
        note_name = self.format_note_name(date)
        path = f"{get_daily_note_base_path()}{note_name}.md"
        return path
    
    def read_daily_note(self, path):
        """Read daily note content"""
        try:
            temp_path = "temp_daily_note_read.md"
            self.webdav.download_file(path, temp_path)
            with open(temp_path, 'r', encoding='utf-8') as f:
                content = f.read()
            os.remove(temp_path)
            return content
        except Exception as e:
            print(f"[DEBUG] Failed to read daily note: {str(e)}")
            return None
    
    def update_daily_note(self, path, content):
        """Update daily note content"""
        try:
            temp_path = "temp_daily_note_update.md"
            with open(temp_path, 'w', encoding='utf-8') as f:
                f.write(content)
            self.webdav.upload_file(temp_path, path)
            os.remove(temp_path)
        except Exception as e:
            print(f"[DEBUG] Failed to update daily note: {str(e)}")
            raise
    
    def create_new_daily_note_content(self, date):
        """Create content for a new daily note"""
        ja_weekdays = ['月', '火', '水', '木', '金', '土', '日']
        weekday_ja = ja_weekdays[date.weekday()]
        
        return f"""---
title: {date.strftime('%Y-%m-%d')}({weekday_ja})
date: {date.strftime('%Y-%m-%d %H:%M:%S')}
---

{get_link_section_heading()}

"""

class LinkSectionManager:
    """Manager for link section operations in daily notes"""
    
    @staticmethod
    def find_next_heading_position(content, start_pos):
        """Find the position of the next heading (H1, H2, or H3) after the given position"""
        pattern = r'\n(#{1,3})\s+'
        match = re.search(pattern, content[start_pos:])
        if match:
            return start_pos + match.start()
        return -1
    
    @staticmethod
    def add_link_to_section(content, link):
        """Add a link to the link section, respecting section boundaries"""
        # Check if link already exists
        if link in content:
            print(f"[DEBUG] Link already exists: {link}")
            return content, False
        
        # Find the link section with more robust search
        heading = get_link_section_heading()
        # First try exact match
        section_pos = content.find(heading)
        print(f"[DEBUG] Exact search for '{heading}' returned position: {section_pos}")
        
        # If not found, try case-insensitive search
        if section_pos == -1:
            section_pos = content.lower().find(heading.lower())
            if section_pos != -1:
                print(f"[DEBUG] Found link section with case-insensitive search at position {section_pos}")
            else:
                print(f"[DEBUG] Link section not found with case-insensitive search either")
                # Debug: show content around potential section headings
                lines = content.split('\n')
                for i, line in enumerate(lines):
                    if '関連リンク' in line or 'リファレンス' in line or '📎' in line:
                        print(f"[DEBUG] Found potential section line {i}: '{line.strip()}'")
        
        if section_pos != -1:
            print(f"[DEBUG] Found existing link section: {heading}")
            section_end_pos = section_pos + len(heading)
            
            # Find the next heading to determine section boundary
            next_heading_pos = LinkSectionManager.find_next_heading_position(content, section_end_pos)
            print(f"[DEBUG] Next heading position: {next_heading_pos}")
            
            if next_heading_pos != -1:
                # Insert link before the next heading
                section_content = content[section_end_pos:next_heading_pos].rstrip()
                print(f"[DEBUG] Section content length: {len(section_content)}")
                # 既存のコンテンツがある場合は改行を追加、ない場合は直接追加
                if section_content:
                    # 既存のコンテンツの先頭に改行があるかチェック
                    if section_content.startswith('\n'):
                        new_content = (content[:section_end_pos] + 
                                     f"\n{link}{section_content}" + 
                                     content[next_heading_pos:])
                    else:
                        new_content = (content[:section_end_pos] + 
                                     f"\n{link}\n{section_content}" + 
                                     content[next_heading_pos:])
                else:
                    # セクションが空の場合、既存の改行を保持してリンクを追加
                    new_content = (content[:section_end_pos] + 
                                 f"\n{link}" + 
                                 content[next_heading_pos:])
            else:
                # No next heading, add to the end of the section
                section_content = content[section_end_pos:].rstrip()
                print(f"[DEBUG] No next heading, section content length: {len(section_content)}")
                # 既存のコンテンツがある場合は改行を追加、ない場合は直接追加
                if section_content:
                    # 既存のコンテンツの先頭に改行があるかチェック
                    if section_content.startswith('\n'):
                        new_content = (content[:section_end_pos] + 
                                     f"\n{link}{section_content}")
                    else:
                        new_content = (content[:section_end_pos] + 
                                     f"\n{link}\n{section_content}")
                else:
                    # セクションが空の場合、既存の改行を保持してリンクを追加
                    new_content = (content[:section_end_pos] + 
                                 f"\n{link}")
            
            print(f"[DEBUG] Adding link to existing section: {link}")
            return new_content, True
        else:
            # Section doesn't exist, but let's double-check by looking for similar headings
            print(f"[DEBUG] Link section not found, checking for similar headings...")
            
            # Look for any heading that might be the link section
            lines = content.split('\n')
            potential_section_line = None
            for i, line in enumerate(lines):
                if '関連リンク' in line or 'リファレンス' in line or '📎' in line:
                    potential_section_line = i
                    print(f"[DEBUG] Found potential section at line {i}: '{line.strip()}'")
                    break
            
            if potential_section_line is not None:
                # Use the found line as the section heading (preserve original spacing)
                actual_heading = lines[potential_section_line]
                print(f"[DEBUG] Using found heading as-is: '{actual_heading}'")
                
                # Find the position of this heading in the content
                section_pos = content.find(actual_heading)
                if section_pos == -1:
                    # Fallback to case-insensitive search preserving spacing
                    lowered = content.lower()
                    section_pos = lowered.find(actual_heading.lower())
                if section_pos != -1:
                    section_end_pos = section_pos + len(actual_heading)
                    
                    # Find the next heading to determine section boundary
                    next_heading_pos = LinkSectionManager.find_next_heading_position(content, section_end_pos)
                    
                    if next_heading_pos != -1:
                        # Insert link before the next heading
                        section_content = content[section_end_pos:next_heading_pos].rstrip()
                        if section_content:
                            if section_content.startswith('\n'):
                                new_content = (content[:section_end_pos] + 
                                             f"\n{link}{section_content}" + 
                                             content[next_heading_pos:])
                            else:
                                new_content = (content[:section_end_pos] + 
                                             f"\n{link}\n{section_content}" + 
                                             content[next_heading_pos:])
                        else:
                            # セクションが空の場合、既存の改行を保持してリンクを追加
                            new_content = (content[:section_end_pos] + 
                                         f"\n{link}" + 
                                         content[next_heading_pos:])
                    else:
                        # No next heading, add to the end of the section
                        section_content = content[section_end_pos:].rstrip()
                        if section_content:
                            if section_content.startswith('\n'):
                                new_content = (content[:section_end_pos] + 
                                             f"\n{link}{section_content}")
                            else:
                                new_content = (content[:section_end_pos] + 
                                             f"\n{link}\n{section_content}")
                        else:
                            # セクションが空の場合、既存の改行を保持してリンクを追加
                            new_content = (content[:section_end_pos] + 
                                         f"\n{link}")
                    
                    print(f"[DEBUG] Adding link to found section: {link}")
                    return new_content, True
            
            # If no section found at all, add it at the end
            print(f"[DEBUG] No link section found, creating new section at the end")
            new_content = content + f"\n\n{heading}\n{link}"
            return new_content, True
    
    @staticmethod
    def clear_section_content(content):
        """Clear the content of the link section while preserving the heading and existing content"""
        heading = get_link_section_heading()
        if heading in content:
            section_pos = content.find(heading)
            section_end_pos = section_pos + len(heading)
            
            # Find the next heading to determine section boundary
            next_heading_pos = LinkSectionManager.find_next_heading_position(content, section_end_pos)
            
            if next_heading_pos != -1:
                # Keep existing content between section heading and next heading
                section_content = content[section_end_pos:next_heading_pos].rstrip()
                if section_content:
                    # If there's existing content, keep it as is
                    print(f"[DEBUG] Preserving existing section content: {len(section_content)} characters")
                    return content, False
                else:
                    # If no existing content, clear the section
                    new_content = content[:section_end_pos] + "\n\n" + content[next_heading_pos:]
                    return new_content, True
            else:
                # No next heading, check if there's existing content
                section_content = content[section_end_pos:].rstrip()
                if section_content:
                    # If there's existing content, keep it as is
                    print(f"[DEBUG] Preserving existing section content: {len(section_content)} characters")
                    return content, False
                else:
                    # If no existing content, clear the section
                    new_content = content[:section_end_pos] + "\n"
                    return new_content, True
        
        return content, False

def add_link_to_daily_note(webdav_client, note_path, title, file_path=None):
    """Add a link to the daily note within the specified section range"""
    print(f"\nProcessing note: {note_path}")
    print(f"Title: {title}")
    if file_path:
        print(f"File path: {file_path}")
    
    try:
        daily_note_manager = DailyNoteManager(webdav_client)
        
        # Read current content
        content = daily_note_manager.read_daily_note(note_path)
        if content is None:
            print("Daily note doesn't exist, skipping...")
            return
        
        # Create the link
        link = f"- [[{title}]]"
        print(f"Created link: {link}")
        
        # Add link to section
        new_content, modified = LinkSectionManager.add_link_to_section(content, link)
        
        if modified:
            daily_note_manager.update_daily_note(note_path, new_content)
            print("Daily note updated successfully")
        else:
            print("Link already exists in daily note")
            
    except Exception as e:
        print(f"Error adding link to daily note: {str(e)}")
        raise
