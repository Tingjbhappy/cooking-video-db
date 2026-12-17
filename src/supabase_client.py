"""Supabase 数据库操作封装"""
from typing import Any, Dict, List, Optional

from supabase import Client, create_client

from src.config import SUPABASE_KEY, SUPABASE_URL


class RecipeDB:
    """美食数据库客户端"""

    def __init__(self, url: str = SUPABASE_URL, key: str = SUPABASE_KEY):
        self.client: Client = create_client(url, key)

    # ---------------- 菜谱 ----------------
    def insert_recipe(
        self,
        title: str,
        subtitle: Optional[str],
        video_url: str,
        source_platform: Optional[str],
        source_author: Optional[str],
        cover_image: Optional[str],
        duration_min: Optional[int],
        difficulty: Optional[str],
        serving_size: Optional[str],
        category: Optional[str],
        cooking_methods: List[str],
        scenes: List[str],
        steps: List[str],
        tips: List[str],
        recipe_no: Optional[str] = None,
        status: str = "active",
    ) -> Dict[str, Any]:
        """插入菜谱主记录"""
        data = {
            "recipe_no": recipe_no,
            "title": title,
            "subtitle": subtitle,
            "video_url": video_url,
            "source_platform": source_platform,
            "source_author": source_author,
            "cover_image": cover_image,
            "duration_min": duration_min,
            "difficulty": difficulty,
            "serving_size": serving_size,
            "category": category,
            "cooking_methods": cooking_methods,
            "scenes": scenes,
            "steps": steps,
            "tips": tips,
            "status": status,
        }
        resp = self.client.table("recipes").insert(data).execute()
        return resp.data[0] if resp.data else {}

    def update_recipe(self, recipe_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """更新菜谱"""
        resp = self.client.table("recipes").update(updates).eq("id", recipe_id).execute()
        return resp.data[0] if resp.data else {}

    def get_recipe(self, recipe_id: str) -> Optional[Dict[str, Any]]:
        resp = self.client.table("recipes").select("*, ingredients:recipe_ingredients(*, ingredient:ingredients(*)), tags:recipe_tags(*, tag:tags(*))").eq("id", recipe_id).limit(1).execute()
        return resp.data[0] if resp and resp.data else None

    def search_recipes(
        self,
        keyword: Optional[str] = None,
        cooking_methods: Optional[List[str]] = None,
        scenes: Optional[List[str]] = None,
        difficulty: Optional[str] = None,
        max_duration: Optional[int] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """多条件检索菜谱"""
        query = self.client.table("recipes").select("*").eq("status", "active")

        if keyword:
            # Supabase 支持 ilike 全文搜索；这里简单用标题模糊匹配
            query = query.ilike("title", f"%{keyword}%")

        if cooking_methods:
            query = query.contains("cooking_methods", cooking_methods)

        if scenes:
            query = query.contains("scenes", scenes)

        if difficulty:
            query = query.eq("difficulty", difficulty)

        if max_duration is not None:
            query = query.lte("duration_min", max_duration)

        resp = query.order("created_at", desc=True).limit(limit).execute()
        return resp.data or []

    # ---------------- 食材 ----------------
    def get_or_create_ingredient(self, name: str, category: Optional[str] = None) -> Dict[str, Any]:
        """获取或创建食材"""
        resp = self.client.table("ingredients").select("*").eq("name", name).limit(1).execute()
        if resp and resp.data:
            return resp.data[0]

        insert_resp = self.client.table("ingredients").insert({"name": name, "category": category}).execute()
        return insert_resp.data[0] if insert_resp and insert_resp.data else {}

    def link_ingredient(
        self,
        recipe_id: str,
        ingredient_id: str,
        quantity: Optional[str] = None,
        note: Optional[str] = None,
    ) -> Dict[str, Any]:
        """关联菜谱与食材"""
        data = {
            "recipe_id": recipe_id,
            "ingredient_id": ingredient_id,
            "quantity": quantity,
            "note": note,
        }
        resp = self.client.table("recipe_ingredients").upsert(data).execute()
        return resp.data[0] if resp.data else {}

    # ---------------- 标签 ----------------
    def get_or_create_tag(self, name: str, tag_type: str) -> Dict[str, Any]:
        resp = self.client.table("tags").select("*").eq("name", name).eq("tag_type", tag_type).limit(1).execute()
        if resp and resp.data:
            return resp.data[0]
        insert_resp = self.client.table("tags").insert({"name": name, "tag_type": tag_type}).execute()
        return insert_resp.data[0] if insert_resp and insert_resp.data else {}

    def link_tag(self, recipe_id: str, tag_id: str) -> Dict[str, Any]:
        data = {"recipe_id": recipe_id, "tag_id": tag_id}
        resp = self.client.table("recipe_tags").upsert(data).execute()
        return resp.data[0] if resp.data else {}

    def list_tags(self, tag_type: Optional[str] = None) -> List[Dict[str, Any]]:
        query = self.client.table("tags").select("*").order("sort_order", desc=False)
        if tag_type:
            query = query.eq("tag_type", tag_type)
        resp = query.execute()
        return resp.data or []

    # ---------------- 任务记录 ----------------
    def create_task(self, video_url: str) -> Dict[str, Any]:
        resp = self.client.table("extraction_tasks").insert({"video_url": video_url}).execute()
        return resp.data[0] if resp.data else {}

    def update_task(
        self,
        task_id: str,
        status: str,
        recipe_id: Optional[str] = None,
        raw_text: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        data = {"status": status}
        if recipe_id:
            data["recipe_id"] = recipe_id
        if raw_text:
            data["raw_text"] = raw_text
        if error_message:
            data["error_message"] = error_message
        resp = self.client.table("extraction_tasks").update(data).eq("id", task_id).execute()
        return resp.data[0] if resp.data else {}
