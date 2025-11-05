# ローカル実行セットアップガイド

このガイドでは、raindrop-to-obsidian-syncをローカルで実行する方法を説明します。

## 前提条件

- Python 3.10以上
- Raindrop APIトークン
- WebDAVサーバーへのアクセス権限

## セットアップ手順

### 1. 環境変数の設定

`env_template.md`を参考に`.env`ファイルを作成し、以下の情報を設定してください：

```bash
cp env_template.md .env
```

`.env`ファイルに以下の情報を設定：

- `RAINDROP_TOKEN`: Raindrop APIトークン
- `WEBDAV_URL`: WebDAVサーバーのURL
- `WEBDAV_USERNAME`: WebDAVのユーザー名
- `WEBDAV_PASSWORD`: WebDAVのパスワード
- `OBSIDIAN_PATH`: ObsidianボールトのWebDAVパス

### 2. 依存関係のインストール

```bash
pip install -r requirements.txt
```

### 3. ローカル実行

#### 方法1: 統合スクリプトを使用（推奨）

```bash
python run_local.py
```

このスクリプトは以下を自動実行します：
- 環境変数のチェック
- 依存関係のインストール
- メインの同期処理

#### 方法2: 個別実行

```bash
# メインの同期処理
python sync.py

# デイリーノートへのリンク追加（必要に応じて）
python local_daily_note_linker.py
```

## 仕様について

### デイリーノートの内部リンク作成期間

- **初回実行時**: 過去1週間分の記事を処理
- **2回目以降**: 前日から当日までの2日間分の記事を処理

### 処理の流れ

1. `last_sync.md`の内容を確認
2. 前回同期以降の新しい記事を取得
3. 記事をMarkdown形式に変換してWebDAVにアップロード
4. デイリーノートに内部リンクを追加
5. 同期時刻を`last_sync.md`に保存

## トラブルシューティング

### よくある問題

1. **環境変数が設定されていない**
   - `.env`ファイルが正しく作成されているか確認
   - 必要な環境変数がすべて設定されているか確認

2. **WebDAV接続エラー**
   - WebDAVのURL、ユーザー名、パスワードが正しいか確認
   - ネットワーク接続を確認

3. **Raindrop APIエラー**
   - APIトークンが有効か確認
   - APIのレート制限に達していないか確認

### デバッグ

詳細なログを確認するには：

```bash
export DEBUG=1
python sync.py
```

## 注意事項

- 初回実行時は過去1週間分の記事を処理するため、時間がかかる場合があります
- WebDAVサーバーへの大量のアップロードが発生する可能性があります
- レート制限を避けるため、記事間で1秒の待機時間が設定されています
