#!/bin/bash
# install-scheduler.sh
# 自動安裝 Obsidian 歸檔排程到 macOS launchd
# 使用方式：bash _scripts/install-scheduler.sh

set -e

# 自動取得 Vault 路徑（此 script 所在的 _scripts/ 的上層）
VAULT_PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLIST_SRC="$VAULT_PATH/_scripts/com.leo.obsidian-archiver.plist"
PLIST_DEST="$HOME/Library/LaunchAgents/com.leo.obsidian-archiver.plist"

echo "📁 Vault 路徑：$VAULT_PATH"
echo "📋 安裝 plist 到：$PLIST_DEST"
echo ""

# 替換 plist 中的 VAULT_PATH 佔位符
sed "s|VAULT_PATH|$VAULT_PATH|g" "$PLIST_SRC" > "$PLIST_DEST"

# 卸載舊版（若已安裝）
launchctl unload "$PLIST_DEST" 2>/dev/null || true

# 安裝新版
launchctl load "$PLIST_DEST"

echo "✅ 排程安裝成功！"
echo "   每天 21:00 自動掃描並歸檔 status: done 的筆記。"
echo ""
echo "📄 執行日誌：$VAULT_PATH/_scripts/archive.log"
echo ""
echo "若要移除排程，執行："
echo "  launchctl unload ~/Library/LaunchAgents/com.leo.obsidian-archiver.plist"
