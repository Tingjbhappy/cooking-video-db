"""快速测试 Supabase 连接"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import SUPABASE_URL, SUPABASE_KEY
from src.supabase_client import RecipeDB

print(f"Supabase URL: {SUPABASE_URL}")
print(f"Key 前20位: {SUPABASE_KEY[:20]}...")

try:
    db = RecipeDB()
    tags = db.list_tags()
    print(f"\n连接成功！共 {len(tags)} 个标签：")
    for t in tags:
        print(f"  [{t['tag_type']}] {t['name']}")

    # 查菜谱
    recipes = db.search_recipes(limit=5)
    print(f"\n现有菜谱：{len(recipes)} 条")

    print("\n✅ Supabase 连接正常，数据库就绪！")
except Exception as e:
    print(f"\n❌ 连接失败：{e}")
    sys.exit(1)
