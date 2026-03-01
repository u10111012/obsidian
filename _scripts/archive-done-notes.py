#!/usr/bin/env python3
"""
archive-done-notes.py
---------------------
掃描 Obsidian Vault，將 frontmatter 中標記 `status: done` 的筆記
自動移入 `40 - Archive/` 資料夾，保留原始子資料夾結構。

使用方式：
  python3 archive-done-notes.py           # 正式執行
  python3 archive-done-notes.py --dry-run # 預覽，不實際移動

觸發條件：
  筆記的 frontmatter 中包含以下任一寫法：
    status: done
    status: Done
    status: archived
"""

import os
import re
import shutil
import yaml
import argparse
from datetime import datetime
from pathlib import Path

# ── 設定 ──────────────────────────────────────────────────────────────────────
VAULT_ROOT = Path(__file__).parent.parent   # _scripts/ 的上層即 Vault 根目錄
ARCHIVE_DIR = VAULT_ROOT / "40 - Archive"
DONE_STATUSES = {"done", "Done", "archived", "Archived"}

# 不掃描的資料夾（相對於 Vault 根目錄）
SKIP_DIRS = {
    ".obsidian",
    ".claude",
    "_scripts",
    "_attachments",
    "40 - Archive",
    "99 - Templates",
    "00 - Inbox",
}

# ── 工具函數 ──────────────────────────────────────────────────────────────────

def parse_frontmatter(filepath: Path) -> dict:
    """讀取 Markdown 檔案的 YAML frontmatter，回傳 dict；解析失敗回傳 {}。"""
    try:
        content = filepath.read_text(encoding="utf-8")
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
        if not match:
            return {}
        return yaml.safe_load(match.group(1)) or {}
    except Exception:
        return {}


def is_done(frontmatter: dict) -> bool:
    """判斷 frontmatter 是否標記為完成。"""
    status = frontmatter.get("status", "")
    return str(status).strip() in DONE_STATUSES


def get_archive_path(filepath: Path) -> Path:
    """
    計算歸檔目標路徑。
    例：10 - Projects/onehub/tickets/AAZ-1993.md
        → 40 - Archive/10 - Projects/onehub/tickets/AAZ-1993.md
    """
    relative = filepath.relative_to(VAULT_ROOT)
    return ARCHIVE_DIR / relative


def collect_done_notes() -> list[Path]:
    """掃描 Vault，回傳所有 status: done 的 .md 檔案路徑。"""
    results = []
    for root, dirs, files in os.walk(VAULT_ROOT):
        root_path = Path(root)
        # 過濾不掃描的資料夾（原地修改 dirs 以阻止遞迴進入）
        dirs[:] = [
            d for d in dirs
            if d not in SKIP_DIRS and not d.startswith(".")
        ]
        for filename in files:
            if not filename.endswith(".md"):
                continue
            filepath = root_path / filename
            fm = parse_frontmatter(filepath)
            if is_done(fm):
                results.append(filepath)
    return results


def archive_notes(dry_run: bool = False) -> None:
    """主流程：掃描並歸檔。"""
    done_notes = collect_done_notes()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    if not done_notes:
        print(f"[{timestamp}] ✅ 沒有找到 status: done 的筆記，Vault 已整潔。")
        return

    print(f"[{timestamp}] 找到 {len(done_notes)} 篇需要歸檔的筆記：\n")
    moved, skipped = 0, 0

    for src in done_notes:
        dest = get_archive_path(src)
        relative_src = src.relative_to(VAULT_ROOT)
        relative_dest = dest.relative_to(VAULT_ROOT)

        if dest.exists():
            print(f"  ⚠️  跳過（目標已存在）: {relative_src}")
            skipped += 1
            continue

        print(f"  📦 {'[預覽] ' if dry_run else ''}移動: {relative_src}")
        print(f"       → {relative_dest}\n")

        if not dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))
            moved += 1
        else:
            moved += 1

    # 摘要
    mode = "（預覽模式，未實際移動）" if dry_run else ""
    print(f"\n── 完成 {mode}──")
    print(f"   已歸檔：{moved} 篇")
    if skipped:
        print(f"   跳過（目標衝突）：{skipped} 篇")


# ── 入口 ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="將 Obsidian Vault 中 status: done 的筆記移入 40 - Archive/"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="預覽模式：只印出會移動哪些檔案，不實際執行",
    )
    args = parser.parse_args()
    archive_notes(dry_run=args.dry_run)
