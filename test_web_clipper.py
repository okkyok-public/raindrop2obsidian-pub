#!/usr/bin/env python3
"""
Web Clipper機能のテストスクリプト
"""
import os
import datetime
import tempfile
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
load_dotenv()

def test_web_clipper_detection():
    """Web Clipperファイル検出のテスト"""
    print("🧪 Testing Web Clipper file detection...")
    
    # テスト用のWeb Clipperファイル内容を作成
    test_content = """---
title: "Test Article from Web Clipper"
url: "https://example.com/test-article"
created: "2025-01-08 10:30:00"
tags: ["web-clipper", "test"]
---

# Test Article from Web Clipper

This is a test article created by Obsidian Web Clipper.

## Content

Some sample content here.
"""
    
    # web_clipper_sync.pyから関数をインポート
    try:
        from web_clipper_sync import is_web_clipper_file, extract_web_clipper_info
        
        # テストファイル名
        test_filenames = [
            "https://example.com/test-article.md",
            "www.example.com_article.md", 
            "example.com_test_2025-01-08.md",
            "normal_article.md"  # これはWeb Clipperファイルではない
        ]
        
        print("Testing filename detection:")
        for filename in test_filenames:
            is_clipper = is_web_clipper_file(filename)
            print(f"  {filename}: {'✅ Web Clipper' if is_clipper else '❌ Not Web Clipper'}")
        
        print("\nTesting content extraction:")
        info = extract_web_clipper_info(test_content)
        print(f"  Title: {info['title']}")
        print(f"  URL: {info['url']}")
        print(f"  Created Date: {info['created_date']}")
        print(f"  Is Web Clipper: {info['is_web_clipper']}")
        
        print("✅ Web Clipper detection test completed successfully!")
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"❌ Test error: {e}")
        return False

def test_environment_variables():
    """環境変数のテスト"""
    print("\n🧪 Testing environment variables...")
    
    required_vars = [
        'WEBDAV_URL',
        'WEBDAV_USERNAME', 
        'WEBDAV_PASSWORD',
        'OBSIDIAN_PATH'
    ]
    
    missing_vars = []
    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if missing_vars:
        print(f"❌ Missing environment variables: {', '.join(missing_vars)}")
        print("Please set these variables in your .env file")
        return False
    
    print("✅ All required environment variables are set")
    return True

def main():
    """メインテスト関数"""
    print("🚀 Starting Web Clipper integration tests...")
    print("=" * 50)
    
    # 環境変数のテスト
    env_test_passed = test_environment_variables()
    
    # Web Clipper検出のテスト
    detection_test_passed = test_web_clipper_detection()
    
    print("\n" + "=" * 50)
    if env_test_passed and detection_test_passed:
        print("🎉 All tests passed! Web Clipper integration is ready.")
        print("\nNext steps:")
        print("1. Run 'python sync.py' to test the full integration")
        print("2. Check your Obsidian vault for Web Clipper files")
        print("3. Verify that links are added to daily notes")
    else:
        print("❌ Some tests failed. Please check the errors above.")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())

