#!/usr/bin/env python3
"""
Local execution script for Raindrop to Obsidian sync
This script replicates the GitHub Actions workflow for local testing
"""
import os
import sys
import subprocess
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def check_environment():
    """少なくとも1つのプロファイル（default/_2~_5）が有効かチェック"""
    suffixes = ["", "_2", "_3", "_4", "_5"]
    for s in suffixes:
        token = os.getenv(f"RAINDROP_TOKEN{s}") or (os.getenv("RAINDROP_TOKEN") if s == "" else None)
        url = os.getenv(f"WEBDAV_URL{s}") or os.getenv(f"WEBDAV_HOSTNAME{s}") or (os.getenv("WEBDAV_URL") if s == "" else None)
        username = os.getenv(f"WEBDAV_USERNAME{s}") or os.getenv(f"WEBDAV_LOGIN{s}") or ((os.getenv("WEBDAV_USERNAME") or os.getenv("WEBDAV_LOGIN")) if s == "" else None)
        password = os.getenv(f"WEBDAV_PASSWORD{s}") or (os.getenv("WEBDAV_PASSWORD") if s == "" else None)
        obsidian = os.getenv(f"OBSIDIAN_PATH{s}") or (os.getenv("OBSIDIAN_PATH") if s == "" else None)
        if token and url and username and password and obsidian:
            print(f"✅ Found valid environment set for profile '{s or 'default'}'")
            return True
    print("❌ No valid environment set found. Please set at least one profile (default or _2~_5)")
    return False

def install_dependencies():
    """Install required Python dependencies"""
    print("📦 Installing Python dependencies...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
        subprocess.run([sys.executable, "-c", "import nltk; nltk.download('punkt')"], check=True)
        print("✅ Dependencies installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False

def run_sync():
    """Run the main sync script"""
    print("🔄 Running Raindrop to Obsidian sync...")
    try:
        result = subprocess.run([sys.executable, "sync.py"], check=True)
        print("✅ Sync completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Sync failed: {e}")
        return False

def main():
    """Main function"""
    print("🚀 Starting local Raindrop to Obsidian sync...")
    print("=" * 50)
    
    # Check environment variables
    if not check_environment():
        sys.exit(1)
    
    # Install dependencies
    if not install_dependencies():
        sys.exit(1)
    
    # Run sync
    if not run_sync():
        sys.exit(1)
    
    print("=" * 50)
    print("🎉 Local sync completed successfully!")
    print("\nNext steps:")
    print("1. Check your Obsidian vault for new articles")
    print("2. Check your daily notes for new links")
    print("3. Review the last_sync.md file for the sync timestamp")
    print("4. Check the last_web_clipper_sync.md file for the Web Clipper sync timestamp")

if __name__ == "__main__":
    main()
