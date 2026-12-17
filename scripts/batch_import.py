"""批量导入：从 CSV/JSON 文件中批量读取视频 URL 并执行提取"""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.pipeline import run_pipeline


def read_urls(path: Path) -> list:
    suffix = path.suffix.lower()
    urls = []
    if suffix == ".json":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                urls = [item if isinstance(item, str) else item.get("url") for item in data]
            elif isinstance(data, dict):
                urls = [data.get("url")]
    elif suffix == ".csv":
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("url"):
                    urls.append(row["url"])
    else:
        with open(path, "r", encoding="utf-8") as f:
            urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    return [u for u in urls if u]


def main():
    parser = argparse.ArgumentParser(description="批量从视频中提取菜谱信息")
    parser.add_argument("input", help="包含视频 URL 的文件（JSON/CSV/TXT）")
    parser.add_argument("--skip-audio", action="store_true", help="仅使用字幕")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"文件不存在: {input_path}")
        sys.exit(1)

    urls = read_urls(input_path)
    print(f"共读取 {len(urls)} 个视频 URL")

    success_count = 0
    for idx, url in enumerate(urls, 1):
        print(f"\n[{idx}/{len(urls)}] 处理 {url}")
        result = run_pipeline(url, skip_audio=args.skip_audio)
        if result["success"]:
            print(f"  ✅ {result['message']}")
            success_count += 1
        else:
            print(f"  ❌ 失败: {result['error']}")

    print(f"\n完成：成功 {success_count}/{len(urls)}")


if __name__ == "__main__":
    main()
