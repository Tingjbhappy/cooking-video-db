"""手动入库：直接接收已提取的菜谱 JSON 数据，写入 Supabase

使用方式：
  1. 从 JSON 文件导入：
     python scripts/import_recipe.py data/recipe.json

  2. 从命令行直接传 JSON 字符串：
     python scripts/import_recipe.py --json '{"title":"...","steps":[...],...}'
"""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

sys.stdout.reconfigure(encoding="utf-8")

from src.config import check_env
from src.supabase_client import RecipeDB


def detect_platform(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if "bilibili" in host:
        return "bilibili"
    if "douyin" in host:
        return "douyin"
    if "xiaohongshu" in host:
        return "xiaohongshu"
    if "youtube" in host or "youtu.be" in host:
        return "youtube"
    return "other"


def generate_recipe_no(db: RecipeDB) -> str:
    """生成 FT-XXXX 编号"""
    import re

    resp = (
        db.client.table("recipes")
        .select("recipe_no")
        .not_.is_("recipe_no", None)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    if resp.data and resp.data[0].get("recipe_no"):
        last = resp.data[0]["recipe_no"]
        m = re.search(r"(\d+)", last)
        if m:
            next_num = int(m.group(1)) + 1
            return f"FT-{next_num:04d}"
    return "FT-0001"


def import_recipe(data: dict, db: RecipeDB = None) -> dict:
    """
    将已提取的菜谱数据写入 Supabase。

    期望的 JSON 格式：
    {
      "title": "菜名",
      "subtitle": "副标题（可选）",
      "video_url": "视频链接",
      "source_author": "原作者（可选）",
      "cover_image": "封面图URL（可选）",
      "duration_min": 15,
      "difficulty": "简单",
      "serving_size": "1个（2人分食）",
      "category": "西式简餐/三明治",
      "cooking_methods": ["烤"],
      "scenes": ["早餐", "下午茶"],
      "ingredients": [
        {"name": "吐司", "quantity": "2片", "note": ""},
        {"name": "芝士片", "quantity": "1片", "note": ""}
      ],
      "steps": ["步骤1", "步骤2"],
      "tips": ["避坑1", "避坑2"]
    }
    """
    check_env()
    db = db or RecipeDB()

    video_url = data.get("video_url", "")
    recipe_no = generate_recipe_no(db)

    # 入库：菜谱主表
    recipe = db.insert_recipe(
        title=data["title"],
        subtitle=data.get("subtitle"),
        video_url=video_url,
        source_platform=detect_platform(video_url) if video_url else None,
        source_author=data.get("source_author"),
        cover_image=data.get("cover_image"),
        duration_min=data.get("duration_min"),
        difficulty=data.get("difficulty"),
        serving_size=data.get("serving_size"),
        category=data.get("category"),
        cooking_methods=data.get("cooking_methods", []),
        scenes=data.get("scenes", []),
        steps=data.get("steps", []),
        tips=data.get("tips", []),
        recipe_no=recipe_no,
    )
    recipe_id = recipe["id"]

    # 入库：食材
    for item in data.get("ingredients", []):
        name = item.get("name") if isinstance(item, dict) else item
        if not name:
            continue
        quantity = item.get("quantity") if isinstance(item, dict) else None
        note = item.get("note") if isinstance(item, dict) else None
        ingredient = db.get_or_create_ingredient(name)
        db.link_ingredient(
            recipe_id=recipe_id,
            ingredient_id=ingredient["id"],
            quantity=quantity,
            note=note,
        )

    # 入库：标签
    for method in data.get("cooking_methods", []):
        tag = db.get_or_create_tag(method, "method")
        db.link_tag(recipe_id, tag["id"])
    for scene in data.get("scenes", []):
        tag = db.get_or_create_tag(scene, "scene")
        db.link_tag(recipe_id, tag["id"])
    if data.get("difficulty"):
        tag = db.get_or_create_tag(data["difficulty"], "difficulty")
        db.link_tag(recipe_id, tag["id"])
    if isinstance(data.get("duration_min"), int):
        for label, minutes in [
            ("≤15分钟", 15), ("≤20分钟", 20), ("≤30分钟", 30),
            ("≤45分钟", 45), ("≤1小时", 60),
        ]:
            if data["duration_min"] <= minutes:
                tag = db.get_or_create_tag(label, "time")
                db.link_tag(recipe_id, tag["id"])
                break
    if data.get("category"):
        tag = db.get_or_create_tag(data["category"], "category")
        db.link_tag(recipe_id, tag["id"])

    return {
        "success": True,
        "recipe_id": recipe_id,
        "recipe_no": recipe_no,
        "title": data["title"],
        "message": f"入库成功: {data['title']} ({recipe_no})",
    }


def main():
    parser = argparse.ArgumentParser(description="手动导入菜谱数据到 Supabase")
    parser.add_argument("file", nargs="?", help="JSON 文件路径")
    parser.add_argument("--json", dest="json_str", help="直接传入 JSON 字符串")
    args = parser.parse_args()

    if args.json_str:
        data = json.loads(args.json_str)
    elif args.file:
        path = Path(args.file)
        if not path.exists():
            print(f"文件不存在: {path}")
            sys.exit(1)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        print("请提供 JSON 文件路径或 --json 参数")
        print()
        print("示例 JSON 格式:")
        print(json.dumps({
            "title": "芝士玉米粒三明治",
            "subtitle": "好利来同款",
            "video_url": "https://www.bilibili.com/video/BVxxx",
            "source_author": "某UP主",
            "duration_min": 15,
            "difficulty": "简单",
            "serving_size": "1个（2人分食）",
            "category": "西式简餐/三明治",
            "cooking_methods": ["烤"],
            "scenes": ["早餐", "下午茶", "儿童加餐", "便当"],
            "ingredients": [
                {"name": "吐司", "quantity": "2片", "note": ""},
                {"name": "甜玉米粒", "quantity": "适量", "note": "水果玉米"},
                {"name": "火腿片", "quantity": "1片", "note": ""},
                {"name": "芝士片", "quantity": "1片", "note": ""},
                {"name": "马苏里拉芝士碎", "quantity": "适量", "note": ""},
                {"name": "蛋黄沙拉酱", "quantity": "适量", "note": ""},
                {"name": "海苔肉松", "quantity": "适量", "note": ""},
                {"name": "蛋黄液", "quantity": "少许", "note": "刷表面"},
                {"name": "欧芹碎", "quantity": "少许", "note": "装饰"}
            ],
            "steps": [
                "吐司切边，涂一层蛋黄沙拉酱",
                "铺上火腿片和芝士片",
                "撒上甜玉米粒和马苏里拉芝士碎",
                "撒上海苔肉松，盖上另一片吐司",
                "表面刷蛋黄液，撒欧芹碎",
                "烤箱180度烤8-10分钟至表面金黄"
            ],
            "tips": [
                "芝士要多放才能拉丝",
                "玉米粒提前沥干水分",
                "烤箱温度根据自家烤箱调整"
            ]
        }, ensure_ascii=False, indent=2))
        sys.exit(1)

    result = import_recipe(data)
    if result["success"]:
        print(result["message"])
        print(f"  Recipe ID: {result['recipe_id']}")
        print(f"  Recipe No: {result['recipe_no']}")
    else:
        print(f"失败: {result.get('error')}")
        sys.exit(1)


if __name__ == "__main__":
    main()
