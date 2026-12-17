"""命令行入口：从做菜教程视频中提取菜谱信息并存入 Supabase"""
import argparse
import sys
from pathlib import Path

# 把项目根目录加入 Python 路径
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.pipeline import run_pipeline


def main():
    parser = argparse.ArgumentParser(description="从做菜教程视频中提取菜谱信息")
    parser.add_argument("url", help="做菜教程视频 URL（B站/抖音/YouTube/小红书等）")
    parser.add_argument(
        "--skip-audio",
        action="store_true",
        help="仅使用字幕，不下载音频进行 Whisper 转录",
    )
    args = parser.parse_args()

    result = run_pipeline(args.url, skip_audio=args.skip_audio)
    if result["success"]:
        print(f"✅ {result['message']}")
        print(f"   Recipe ID: {result['recipe_id']}")
        print(f"   Recipe No: {result['recipe_no']}")
    else:
        print(f"❌ 提取失败: {result['error']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
