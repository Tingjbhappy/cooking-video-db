"""视频 -> 菜谱数据库 完整流水线"""
import re
from typing import Optional
from urllib.parse import urlparse

from src.config import check_env
from src.llm_extractor import RecipeExtractor
from src.supabase_client import RecipeDB
from src.video_processor import VideoProcessor


def detect_platform(url: str) -> Optional[str]:
    """根据 URL 识别视频平台"""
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
    resp = db.client.table("recipes").select("recipe_no").not_.is_("recipe_no", None).order("created_at", desc=True).limit(1).execute()
    if resp.data and resp.data[0].get("recipe_no"):
        last = resp.data[0]["recipe_no"]
        m = re.search(r"(\d+)", last)
        if m:
            next_num = int(m.group(1)) + 1
            return f"FT-{next_num:04d}"
    return "FT-0001"


def run_pipeline(
    video_url: str,
    db: Optional[RecipeDB] = None,
    processor: Optional[VideoProcessor] = None,
    extractor: Optional[RecipeExtractor] = None,
    skip_audio: bool = False,
) -> dict:
    """
    执行完整提取流程：
    1. 创建任务记录
    2. 下载视频/提取字幕或音频转录
    3. LLM 抽取结构化信息
    4. 写入 Supabase
    5. 返回结果摘要
    """
    check_env()

    db = db or RecipeDB()
    processor = processor or VideoProcessor()
    extractor = extractor or RecipeExtractor()

    # 创建任务
    task = db.create_task(video_url)
    task_id = task["id"]

    try:
        db.update_task(task_id, status="running")

        # 提取文本与元信息
        if skip_audio:
            info = processor.download_info(video_url)
            text = processor.extract_subtitle_text(info) or ""
        else:
            text, info = processor.process(video_url, task_id=task_id)

        if not text or len(text.strip()) < 20:
            raise ValueError("未能提取到有效视频文本，请检查字幕或音频。")

        # LLM 抽取
        extracted = extractor.extract(text)

        # 生成编号
        recipe_no = generate_recipe_no(db)

        # 入库：菜谱主表
        recipe = db.insert_recipe(
            title=extracted["title"],
            subtitle=extracted.get("subtitle"),
            video_url=video_url,
            source_platform=detect_platform(video_url),
            source_author=extracted.get("source_author") or info.get("uploader"),
            cover_image=info.get("thumbnail"),
            duration_min=extracted.get("duration_min"),
            difficulty=extracted.get("difficulty"),
            serving_size=extracted.get("serving_size"),
            category=extracted.get("category"),
            cooking_methods=extracted.get("cooking_methods", []),
            scenes=extracted.get("scenes", []),
            steps=extracted.get("steps", []),
            tips=extracted.get("tips", []),
            recipe_no=recipe_no,
        )
        recipe_id = recipe["id"]

        # 入库：食材
        for item in extracted.get("ingredients", []):
            name = item.get("name")
            if not name:
                continue
            ingredient = db.get_or_create_ingredient(name)
            db.link_ingredient(
                recipe_id=recipe_id,
                ingredient_id=ingredient["id"],
                quantity=item.get("quantity"),
                note=item.get("note"),
            )

        # 入库：标签
        # 做法
        for method in extracted.get("cooking_methods", []):
            tag = db.get_or_create_tag(method, "method")
            db.link_tag(recipe_id, tag["id"])
        # 场景
        for scene in extracted.get("scenes", []):
            tag = db.get_or_create_tag(scene, "scene")
            db.link_tag(recipe_id, tag["id"])
        # 难度
        if extracted.get("difficulty"):
            tag = db.get_or_create_tag(extracted["difficulty"], "difficulty")
            db.link_tag(recipe_id, tag["id"])
        # 耗时标签
        if isinstance(extracted.get("duration_min"), int):
            for label, minutes in [("≤15分钟", 15), ("≤20分钟", 20), ("≤30分钟", 30), ("≤45分钟", 45), ("≤1小时", 60)]:
                if extracted["duration_min"] <= minutes:
                    tag = db.get_or_create_tag(label, "time")
                    db.link_tag(recipe_id, tag["id"])
                    break
        # 品类
        if extracted.get("category"):
            tag = db.get_or_create_tag(extracted["category"], "category")
            db.link_tag(recipe_id, tag["id"])

        # 更新任务为成功
        db.update_task(task_id, status="success", recipe_id=recipe_id, raw_text=text)

        return {
            "success": True,
            "recipe_id": recipe_id,
            "recipe_no": recipe_no,
            "title": extracted["title"],
            "message": f"成功提取并保存：{extracted['title']} ({recipe_no})",
        }

    except Exception as e:
        db.update_task(task_id, status="failed", error_message=str(e))
        return {
            "success": False,
            "task_id": task_id,
            "error": str(e),
        }
