"""通过 Supabase REST API 初始化数据库"""
import sys
import os
from pathlib import Path

# 强制 UTF-8 输出（Windows 控制台默认 GBK）
sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import requests
from src.config import SUPABASE_URL, SUPABASE_KEY

headers = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
}

print("Supabase URL:", SUPABASE_URL)
print("Key 前20位:", SUPABASE_KEY[:20], "...")
print()

# 检查 tags 表是否存在
print("检查 tags 表是否存在...")
resp = requests.get(
    f"{SUPABASE_URL}/rest/v1/tags?select=id&limit=1",
    headers=headers,
    timeout=30,
)

if resp.status_code == 200:
    data = resp.json()
    print(f"[OK] 数据库已就绪! tags 表存在, 当前数据: {len(data)} 条")
    resp2 = requests.get(
        f"{SUPABASE_URL}/rest/v1/tags?select=name,tag_type&order=sort_order",
        headers=headers,
        timeout=30,
    )
    if resp2.status_code == 200:
        tags = resp2.json()
        for t in tags:
            print(f"  [{t['tag_type']}] {t['name']}")
    sys.exit(0)

elif resp.status_code == 404:
    print("[FAIL] 表尚未创建!")
    print()
    print("请在 Supabase Dashboard 的 SQL Editor 中执行以下操作:")
    print("  1. 打开 https://supabase.com/dashboard/project/zlavtwiuqabagzlzubuy/sql/new")
    print("  2. 复制 F:\\cooking-video-db\\config\\schema.sql 的全部内容")
    print("  3. 粘贴到 SQL Editor 并点 Run")
    print()
    print("执行完后重新运行此脚本验证。")
    sys.exit(1)

else:
    print(f"检查失败: {resp.status_code}")
    print(resp.text[:500])
    sys.exit(1)
