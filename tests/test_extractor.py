"""LLM 抽取模块的单元测试"""
import pytest

from src.llm_extractor import RecipeExtractor


def test_parse_json_with_markdown():
    extractor = RecipeExtractor(api_key="dummy")
    content = '```json\n{"title": "测试菜", "duration_min": 15}\n```'
    result = extractor._parse_json(content)
    assert result["title"] == "测试菜"
    assert result["duration_min"] == 15


def test_parse_json_ingredients_string():
    extractor = RecipeExtractor(api_key="dummy")
    content = '{"title": "测试", "ingredients": ["鸡蛋", "面粉"]}'
    result = extractor._parse_json(content)
    assert result["ingredients"][0]["name"] == "鸡蛋"
    assert result["ingredients"][1]["name"] == "面粉"


def test_parse_json_invalid():
    extractor = RecipeExtractor(api_key="dummy")
    with pytest.raises(ValueError):
        extractor._parse_json("not a json")
