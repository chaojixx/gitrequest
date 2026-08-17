"""
数据分析模块 - 增长率 / 语言热度 / 爆款识别 / 趋势分析
"""

from typing import Dict, List, Optional

import pandas as pd

from config import TREND_DAYS, TREND_TOP_N, VIRAL_THRESHOLD
from src.database import Database


class Analyzer:
    """基于数据库快照计算趋势指标。"""

    def __init__(self, db: Optional[Database] = None) -> None:
        self.db = db or Database()

    # ---------- 增长率 ----------
    @staticmethod
    def compute_growth_rate(prev_total: int, curr_total: int) -> float:
        """日增长率：(今日总Star - 昨日总Star) / 昨日总Star。昨日为 0 时返回 0。"""
        if prev_total <= 0:
            return 0.0
        return (curr_total - prev_total) / prev_total

    def get_growth_rates(self, crawl_date: str, days: int = 2) -> pd.DataFrame:
        """计算 crawl_date 相对前一天的增长率，返回按增长率降序的 DataFrame。

        列: repo_name, language, total_stars, prev_total_stars, growth_rate, stars_today
        """
        today = self.db.get_trending_by_date(crawl_date)
        if today.empty:
            return pd.DataFrame(
                columns=["repo_name", "language", "total_stars",
                         "prev_total_stars", "growth_rate", "stars_today"]
            )
        dates = self.db.get_dates()
        prev_date = None
        for d in dates:  # dates 已倒序
            if d < crawl_date:
                prev_date = d
                break
        prev = self.db.get_trending_by_date(prev_date) if prev_date else pd.DataFrame()
        prev_map = (
            prev.set_index("repo_name")["total_stars"].to_dict() if not prev.empty else {}
        )
        today = today.copy()
        today["prev_total_stars"] = today["repo_name"].map(
            lambda n: prev_map.get(n, 0)
        )
        today["growth_rate"] = today.apply(
            lambda r: self.compute_growth_rate(int(r["prev_total_stars"]), int(r["total_stars"])),
            axis=1,
        )
        return today.sort_values("growth_rate", ascending=False).reset_index(drop=True)

    # ---------- 汇总分析 ----------
    def analyze(self, crawl_date: str) -> Dict:
        """生成指定日期的完整分析结果（文档 2.3 输出格式）。"""
        df = self.db.get_trending_by_date(crawl_date)
        total_repos = len(df)

        # 语言热度
        lang_df = self.db.get_language_ranking(crawl_date)
        languages = {
            row["language"]: {
                "count": int(row["repo_count"]),
                "total_stars": int(row["total_stars"] or 0),
            }
            for _, row in lang_df.iterrows()
        }

        # 爆款仓库
        viral_mask = df["stars_today"] > VIRAL_THRESHOLD if not df.empty else pd.Series(dtype=bool)
        viral_repos = (
            df[viral_mask][["repo_name", "stars_today", "total_stars", "language"]]
            .to_dict("records")
            if not df.empty
            else []
        )
        for v in viral_repos:
            v["is_viral"] = True

        # Top 仓库（按今日 Star，附增长率）
        growth = self.get_growth_rates(crawl_date)
        top_repos: List[Dict] = []
        if not df.empty:
            for _, row in df.head(TREND_TOP_N).iterrows():
                g = growth[growth["repo_name"] == row["repo_name"]]
                top_repos.append({
                    "name": row["repo_name"],
                    "stars_today": int(row["stars_today"]),
                    "total_stars": int(row["total_stars"]),
                    "language": row["language"],
                    "growth_rate": float(g.iloc[0]["growth_rate"]) if not g.empty else 0.0,
                })

        return {
            "date": crawl_date,
            "total_repos": total_repos,
            "total_stars": int(df["total_stars"].sum()) if not df.empty else 0,
            "viral_count": len(viral_repos),
            "languages": languages,
            "top_repos": top_repos,
            "viral_repos": viral_repos,
            "trend_data": self.get_trend_data(crawl_date, days=TREND_DAYS),
            "growth_rates": growth,
        }

    # ---------- 趋势分析 ----------
    def get_trend_data(self, crawl_date: str, days: int = TREND_DAYS) -> pd.DataFrame:
        """过去 days 天所有仓库的 Star 趋势（长表）。"""
        dates = self.db.get_dates()
        window = [d for d in dates if d <= crawl_date][:days]
        if not window:
            return pd.DataFrame(columns=["crawl_date", "repo_name", "total_stars"])
        frames = []
        for d in reversed(window):
            f = self.db.get_trending_by_date(d)
            if f.empty:
                continue
            f = f.copy()
            f["crawl_date"] = d  # get_trending_by_date 不含日期列，手动补上
            frames.append(f[["crawl_date", "repo_name", "total_stars"]])
        if not frames:
            return pd.DataFrame(columns=["crawl_date", "repo_name", "total_stars"])
        return pd.concat(frames, ignore_index=True)

    def get_top_growth(self, crawl_date: str, days: int = TREND_DAYS, n: int = 10) -> pd.DataFrame:
        """过去 days 天内增长率 Top n 仓库。

        以窗口首末两天的 total_stars 计算整体增长率。
        """
        dates = self.db.get_dates()
        window = [d for d in dates if d <= crawl_date][:days]
        if len(window) < 2:
            return pd.DataFrame(columns=["repo_name", "growth_rate", "total_stars"])
        first = self.db.get_trending_by_date(window[-1])
        last = self.db.get_trending_by_date(window[0])
        if first.empty or last.empty:
            return pd.DataFrame(columns=["repo_name", "growth_rate", "total_stars"])
        first_map = first.set_index("repo_name")["total_stars"].to_dict()
        rows = []
        for _, r in last.iterrows():
            prev = int(first_map.get(r["repo_name"], 0))
            rows.append({
                "repo_name": r["repo_name"],
                "language": r["language"],
                "total_stars": int(r["total_stars"]),
                "growth_rate": self.compute_growth_rate(prev, int(r["total_stars"])),
            })
        out = pd.DataFrame(rows).sort_values("growth_rate", ascending=False)
        return out.head(n).reset_index(drop=True)
