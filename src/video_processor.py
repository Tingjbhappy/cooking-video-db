"""视频下载、字幕提取、音频转录"""
import json
import re
import subprocess
from pathlib import Path
from typing import Optional, Tuple

import whisper
from yt_dlp import YoutubeDL

from src.config import (
    AUDIO_DIR,
    PROXY,
    TMP_DIR,
    TRANSCRIPT_DIR,
    VIDEO_DIR,
    WHISPER_DEVICE,
    WHISPER_MODEL,
)


class VideoProcessor:
    """处理做菜教程视频：下载、提取字幕/音频、转录"""

    def __init__(
        self,
        whisper_model: str = WHISPER_MODEL,
        device: str = WHISPER_DEVICE,
    ):
        self._whisper = None
        self.whisper_model_name = whisper_model
        self.device = device

    @property
    def whisper_model(self):
        """延迟加载 Whisper 模型"""
        if self._whisper is None:
            self._whisper = whisper.load_model(
                self.whisper_model_name, device=self.device
            )
        return self._whisper

    def download_info(self, url: str) -> dict:
        """获取视频元信息（标题、作者、封面、可用字幕等）"""
        ydl_opts = {
            "quiet": True,
            "skip_download": True,
            "proxy": PROXY,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["zh-CN", "zh-Hans", "zh", "en"],
        }
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
        return {
            "title": info.get("title", ""),
            "uploader": info.get("uploader", ""),
            "thumbnail": info.get("thumbnail", ""),
            "duration": info.get("duration", 0),
            "description": info.get("description", ""),
            "subtitles": info.get("subtitles", {}),
            "automatic_captions": info.get("automatic_captions", {}),
            "original_info": info,
        }

    def download_audio(self, url: str, task_id: Optional[str] = None) -> Path:
        """下载视频音频为 WAV（16kHz 单声道，适合 Whisper）"""
        out_dir = AUDIO_DIR / (task_id or "default")
        out_dir.mkdir(parents=True, exist_ok=True)
        out_template = str(out_dir / "%(title).80s")

        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": out_template,
            "proxy": PROXY,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "wav",
                    "preferredquality": "16k",
                }
            ],
        }
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            # 找到下载后的文件
            filename = ydl.prepare_filename(info)
            audio_path = Path(filename).with_suffix(".wav")
            if not audio_path.exists():
                # 有时后缀会被替换
                candidates = list(out_dir.glob("*.wav"))
                if candidates:
                    audio_path = candidates[0]
        return audio_path

    def extract_subtitle_text(self, info: dict) -> Optional[str]:
        """优先返回中文字幕文本，没有则返回 None"""
        # 优先级：人工字幕 > 自动字幕
        candidates = [info.get("subtitles", {}), info.get("automatic_captions", {})]
        for source in candidates:
            for lang in ["zh-CN", "zh-Hans", "zh", "zh-TW", "zh-Hant"]:
                if lang in source:
                    return self._parse_subtitle_entries(source[lang])
        return None

    def _parse_subtitle_entries(self, entries: list) -> str:
        """解析 yt-dlp 返回的字幕条目，返回纯文本"""
        texts = []
        for entry in entries:
            data = entry.get("data") or entry.get("url")
            if not data:
                continue
            # 如果是 vtt/srt URL，需要下载
            if data.startswith("http"):
                try:
                    import urllib.request

                    req = urllib.request.Request(
                        data, headers={"User-Agent": "Mozilla/5.0"}
                    )
                    with urllib.request.urlopen(req, timeout=30) as resp:
                        content = resp.read().decode("utf-8", errors="ignore")
                except Exception:
                    continue
            else:
                content = data
            texts.append(self._clean_subtitle(content))
        return "\n".join(t.strip() for t in texts if t.strip())

    def _clean_subtitle(self, content: str) -> str:
        """去除字幕时间戳、HTML 标签、重复行"""
        # 移除 WEBVTT/SRT 时间戳行
        lines = []
        for line in content.splitlines():
            line = line.strip()
            if not line:
                continue
            if re.match(r"^\d+$", line):
                continue
            if re.match(r"\d{1,2}:\d{2}:\d{2}", line):
                continue
            line = re.sub(r"<[^>]+>", "", line)
            lines.append(line)
        # 去重相邻重复
        deduped = []
        for line in lines:
            if not deduped or deduped[-1] != line:
                deduped.append(line)
        return "\n".join(deduped)

    def transcribe_audio(self, audio_path: Path) -> str:
        """使用 Whisper 转录音频"""
        result = self.whisper_model.transcribe(
            str(audio_path), language="zh", fp16=False
        )
        return result.get("text", "")

    def process(
        self, url: str, task_id: Optional[str] = None
    ) -> Tuple[str, dict]:
        """
        主流程：下载信息 -> 尝试字幕 -> 无字幕则转录音频
        返回: (文本, 视频元信息)
        """
        info = self.download_info(url)

        # 1. 先尝试字幕
        text = self.extract_subtitle_text(info)

        # 2. 没有字幕则下载音频转录
        if not text or len(text.strip()) < 50:
            audio_path = self.download_audio(url, task_id=task_id)
            text = self.transcribe_audio(audio_path)

        return text, info
