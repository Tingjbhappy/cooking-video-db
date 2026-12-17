"""调用 LLM 从视频文本中提取结构化菜谱信息"""
import json
import re
from typing import Any, Dict, List

from openai import OpenAI

from src.config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL


EXTRACTION_PROMPT = """你是一位美食信息整理专家。请根据下面这段做菜教程视频的语音/字幕文本，提取并整理出结构化信息。

要求：
1. 只输出一个合法的 JSON 对象，不要包含 markdown 代码块、解释或额外文字。
2. 如果文本中某字段信息缺失，使用 null 或空数组 []。
3. 时间统一换算为分钟整数。
4. 步骤要按制作顺序整理，每条步骤一句话，保留关键温度/时间/火候。
5. 食材要尽量详细，标注规格（如"马苏里拉芝士碎"而不是只写"芝士"）。
6. 做法标签请从 [烤, 煎, 炖, 蒸, 煮, 炒, 炸, 凉拌, 空气炸锅] 中选择，可多个。
7. 场景标签请从 [早餐, 午餐, 晚餐, 下午茶, 夜宵, 便当, 儿童加餐, 待客, 节日] 中选择，可多个。
8. 难度请从 [简单, 中等, 困难] 中选择。

输出 JSON 字段如下：
{
  "title": "菜名（可含副标题/同款说明）",
  "subtitle": "副标题，没有则 null",
  "duration_min": 15,
  "difficulty": "简单",
  "serving_size": "1个（2人分食）",
  "category": "西式简餐/三明治",
  "cooking_methods": ["烤"],
  "scenes": ["早餐", "下午茶", "儿童加餐", "便当"],
  "ingredients": [
    {"name": "吐司", "quantity": "2片", "note": ""},
    {"name": "甜玉米粒", "quantity": "适量", "note": "水果玉米"},
    {"name": "火腿片", "quantity": "1片", "note": ""}
  ],
  "steps": ["步骤1", "步骤2"],
  "tips": ["避坑1", "避坑2"],
  "source_author": "原作者名（文本中可推断则填，否则 null）"
}

视频文本：
{text}
"""


class RecipeExtractor:
    """基于 LLM 的菜谱信息提取器"""

    def __init__(self, api_key: str = OPENAI_API_KEY, model: str = OPENAI_MODEL):
        self.client = OpenAI(api_key=api_key, base_url=OPENAI_BASE_URL)
        self.model = model

    def extract(self, text: str, max_tokens: int = 2000) -> Dict[str, Any]:
        """从视频文本中提取结构化菜谱信息"""
        prompt = EXTRACTION_PROMPT.format(text=text[:12000])  # 截断避免过长
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": "你是一个严格输出 JSON 的美食信息整理助手。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        return self._parse_json(content)

    def _parse_json(self, content: str) -> Dict[str, Any]:
        """解析并清理 LLM 返回的 JSON"""
        # 去除可能的 markdown 代码块
        content = re.sub(r"^```(?:json)?\s*", "", content.strip())
        content = re.sub(r"\s*```$", "", content.strip())
        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM 返回不是合法 JSON: {e}\n内容: {content[:500]}")

        # 标准化字段
        data.setdefault("subtitle", None)
        data.setdefault("duration_min", None)
        data.setdefault("difficulty", None)
        data.setdefault("serving_size", None)
        data.setdefault("category", None)
        data.setdefault("cooking_methods", [])
        data.setdefault("scenes", [])
        data.setdefault("ingredients", [])
        data.setdefault("steps", [])
        data.setdefault("tips", [])
        data.setdefault("source_author", None)

        # 清理食材字段
        cleaned_ingredients = []
        for item in data["ingredients"]:
            if isinstance(item, str):
                cleaned_ingredients.append({"name": item, "quantity": None, "note": None})
            elif isinstance(item, dict):
                cleaned_ingredients.append({
                    "name": item.get("name", ""),
                    "quantity": item.get("quantity") or item.get("amount"),
                    "note": item.get("note"),
                })
        data["ingredients"] = cleaned_ingredients

        return data

    def suggest_tags(self, title: str, text: str) -> Dict[str, List[str]]:
        """为已有菜谱补充/校正标签（可选）"""
        prompt = f"""根据菜名和视频文本，推荐合适的标签。
只输出 JSON：{{"cooking_methods": [], "scenes": [], "difficulty": "", "duration_min": null}}
菜名：{title}
文本：{text[:3000]}
"""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        return self._parse_json(response.choices[0].message.content or "{}")
