"""
生成最近 N 天的历史示例数据（交付物要求数据库含至少 7 天数据）。

直接使用 GitHub Search API 兜底源，每天抓取一次"全部语言"并存储到对应日期，
跳过网页重试等待，速度较快。

用法：python scripts/generate_history.py --days 7
"""

import argparse
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.crawler import Crawler  # noqa: E402
from src.database import Database  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="生成历史示例数据")
    parser.add_argument("--days", type=int, default=7, help="生成天数（默认 7）")
    args = parser.parse_args()

    db = Database()
    crawler = Crawler()
    today = date.today()

    total_saved = 0
    for i in range(args.days - 1, -1, -1):
        d = today - timedelta(days=i)
        repos = crawler.fetch_via_api("", "daily", max_repos=25)
        saved = db.save_trending_data(repos, d.isoformat())
        total_saved += saved
        print(f"{d.isoformat()}: 抓取 {len(repos)} 条，写入 {saved} 条")
        time.sleep(0.5)

    print(f"\n完成！共生成 {args.days} 天数据，累计写入 {total_saved} 条快照。")
    print(f"数据库日期范围: {db.get_dates()[-1]} ~ {db.get_dates()[0]}")


if __name__ == "__main__":
    main()
