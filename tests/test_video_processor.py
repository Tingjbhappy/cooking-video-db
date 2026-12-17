"""视频处理模块的单元测试"""
from pathlib import Path

from src.video_processor import VideoProcessor


def test_clean_subtitle():
    processor = VideoProcessor()
    raw = """WEBVTT

00:00:01.000 --> 00:00:03.000
<b>大家好</b>

00:00:03.000 --> 00:00:05.000
大家好

00:00:05.000 --> 00:00:07.000
今天做三明治
"""
    cleaned = processor._clean_subtitle(raw)
    assert "大家好" in cleaned
    assert "<b>" not in cleaned
    assert "00:00" not in cleaned
