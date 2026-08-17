"""
GitHub Trending 自动化分析工具 - 主入口

用法：
    python main.py --run-now          # 立即执行一次完整流程
    python main.py --run-now --language Python   # 只抓指定语言
    python main.py --schedule         # 进入定时模式（每天 UTC 0:00）
"""

import argparse
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import schedule

from config import CRAWL_CONFIG, PIPELINE_LOG, SCHEDULE_TIME
from src.analyzer import Analyzer
from src.crawler import Crawler
from src.database import Database
from src.report import ReportGenerator
from src.visualizer import Visualizer

# 统一日志入口：root logger 写 PIPELINE_LOG，控制台同步输出。
# 子模块（crawler/visualizer 等）日志通过 propagate 汇入 root，集中可查。
logging.basicConfig(
    filename=str(PIPELINE_LOG),
    level=logging.INFO,
    encoding="utf-8",  # 中文 Windows 下避免 GBK 编码问题
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
_console_handler = logging.StreamHandler()
_console_handler.setFormatter(
    logging.Formatter("[%(levelname)s] %(name)s: %(message)s")
)
logging.getLogger().addHandler(_console_handler)
logger = logging.getLogger("pipeline")


def run_pipeline(
    languages: Optional[List[str]] = None,
    since: str = "daily",
    use_api_fallback: bool = True,
    crawl_date: Optional[str] = None,
) -> Path:
    """执行完整 Pipeline：抓取 → 存储 → 分析 → 图表 → 报告。返回报告路径。"""
    crawl_date = crawl_date or datetime.now(timezone.utc).date().isoformat()  # UTC 日期
    logger.info("========== Pipeline 开始 date=%s ==========", crawl_date)

    # 1. 抓取
    crawler = Crawler()
    config = dict(CRAWL_CONFIG)
    if languages is not None:
        config["languages"] = languages
    config["since"] = since
    crawler.config = config
    crawled = crawler.crawl_all(use_api_fallback=use_api_fallback)
    total = sum(len(v) for v in crawled.values())
    logger.info("抓取完成：%d 个语言分组，共 %d 条仓库数据", len(crawled), total)

    # 2. 存储
    db = Database()
    saved = 0
    for lang, repos in crawled.items():
        saved += db.save_trending_data(repos, crawl_date)
    logger.info("存储完成：写入/更新 %d 条快照", saved)

    # 3. 分析
    analyzer = Analyzer(db)
    analysis = analyzer.analyze(crawl_date)
    # 附带 Top 20 表格行（供报告渲染）
    analysis["table_rows"] = db.get_trending_by_date(crawl_date).to_dict("records")
    logger.info(
        "分析完成：%d 个仓库，%d 个语言，%d 个爆款",
        analysis["total_repos"], len(analysis["languages"]), analysis["viral_count"],
    )

    # 4. 图表
    df = db.get_trending_by_date(crawl_date)
    visualizer = Visualizer()
    chart_paths = visualizer.save_charts(crawl_date, df, analysis["trend_data"])

    # 5. 报告
    report = ReportGenerator()
    report_path = report.generate_report(analysis, chart_paths, since=since)
    logger.info("报告已生成: %s", report_path)
    logger.info("========== Pipeline 完成 ==========")
    return report_path


def run_scheduler() -> None:
    """每天定时执行一次（schedule 库按服务器本地时间）。"""
    schedule.every().day.at(SCHEDULE_TIME).do(
        lambda: run_pipeline(languages=CRAWL_CONFIG["languages"])
    )
    logger.info("定时任务已启动，每天 %s（服务器本地时间）执行；报告日期按 UTC 计算", SCHEDULE_TIME)
    while True:
        schedule.run_pending()
        time.sleep(60)


def main() -> None:
    # 避免 Windows GBK 控制台打印 Unicode 崩溃
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - 非交互环境可能不支持
        pass

    parser = argparse.ArgumentParser(description="GitHub Trending 自动化分析工具")
    parser.add_argument("--run-now", action="store_true", help="立即执行一次完整流程")
    parser.add_argument("--schedule", action="store_true", help="进入定时模式")
    parser.add_argument("--language", action="append", default=None,
                        help="指定语言（可多次，默认全部）")
    parser.add_argument("--since", default="daily",
                        choices=["daily", "weekly", "monthly"], help="时间范围")
    parser.add_argument("--no-api-fallback", action="store_true",
                        help="网页抓取失败时不使用 API 兜底源")
    parser.add_argument("--date", default=None,
                        help="指定 crawl_date（YYYY-MM-DD），默认今天")
    args = parser.parse_args()

    if args.run_now:
        languages = args.language or CRAWL_CONFIG["languages"]
        report_path = run_pipeline(
            languages=languages,
            since=args.since,
            use_api_fallback=not args.no_api_fallback,
            crawl_date=args.date,
        )
        print(f"\n报告已生成：{report_path}")
    elif args.schedule:
        run_scheduler()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
