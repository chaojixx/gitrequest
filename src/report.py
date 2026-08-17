"""
报告模块 - 使用 Jinja2 生成 HTML 日报
"""

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from config import REPORT_DIR, STATIC_DIR, TEMPLATE_DIR, TOP_REPOS_N

SINCE_LABELS = {"daily": "每日", "weekly": "每周", "monthly": "每月"}


class ReportGenerator:
    """根据分析结果渲染 HTML 日报。"""

    def __init__(self, template_dir: Path = TEMPLATE_DIR) -> None:
        self.env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(["html"]),  # 防止外部数据注入 HTML/JS
        )

    def generate_report(
        self,
        analysis: Dict,
        chart_paths: Optional[List[Path]] = None,
        out_dir: Optional[Path] = None,
        since: str = "daily",
    ) -> Path:
        """生成日报 HTML，返回报告文件路径。"""
        crawl_date = analysis["date"]
        out_dir = out_dir or (REPORT_DIR / crawl_date)
        out_dir.mkdir(parents=True, exist_ok=True)

        # 复制 CSS 到报告目录
        shutil.copyfile(STATIC_DIR / "css" / "style.css", out_dir / "style.css")

        # 图表相对路径（reports/{date}/ 相对 static/images/{date}/）
        chart_paths = chart_paths or []
        chart_map = {
            "pie_chart": self._rel_chart(out_dir, chart_paths, "chart1_pie.png"),
            "bar_chart": self._rel_chart(out_dir, chart_paths, "chart2_bar.png"),
            "line_chart": self._rel_chart(out_dir, chart_paths, "chart3_line.png"),
        }

        # Top 20 表格数据
        df_rows = analysis.get("table_rows") or []
        table_rows = [
            {
                "rank": i + 1,
                "repo_name": r["repo_name"],
                "language": r["language"],
                "stars_today": r["stars_today"],
                "total_stars": r["total_stars"],
                "total_forks": r["total_forks"],
            }
            for i, r in enumerate(df_rows[:TOP_REPOS_N])
        ]

        # 语言占比
        languages = analysis.get("languages", {})
        total = analysis.get("total_repos", 0) or 1
        languages_with_share = {
            lang: {**info, "share": info["count"] / total}
            for lang, info in languages.items()
        }

        template = self.env.get_template("report.html")
        html = template.render(
            date=crawl_date,
            since_label=SINCE_LABELS.get(since, since),
            total_repos=analysis.get("total_repos", 0),
            total_stars=analysis.get("total_stars", 0),
            viral_count=analysis.get("viral_count", 0),
            pie_chart=chart_map["pie_chart"],
            bar_chart=chart_map["bar_chart"],
            line_chart=chart_map["line_chart"],
            table_rows=table_rows,
            languages=languages_with_share,
            generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

        report_path = out_dir / "report.html"
        report_path.write_text(html, encoding="utf-8")
        return report_path

    @staticmethod
    def _rel_chart(out_dir: Path, chart_paths: List[Path], fname: str) -> str:
        """返回图表相对报告目录的路径；找不到时返回空串。"""
        for p in chart_paths:
            if Path(p).name == fname:
                try:
                    return os.path.relpath(
                        Path(p).resolve(), out_dir.resolve()
                    ).replace("\\", "/")
                except ValueError:
                    return str(Path(p)).replace("\\", "/")
        return ""
