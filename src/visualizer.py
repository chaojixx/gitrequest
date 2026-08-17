"""
可视化模块 - matplotlib 图表生成（饼图/柱状图/折线图）

图表输出 PNG，300dpi，自动配置中文字体。
"""

import logging
from pathlib import Path
from typing import List, Optional

import matplotlib
matplotlib.use("Agg")  # 无 GUI 环境后端
import matplotlib.pyplot as plt
from matplotlib import font_manager

from config import CHART_DPI, CHART_STYLE, CHINESE_FONTS, IMAGE_DIR, TOP_REPOS_N, TREND_TOP_N

logger = logging.getLogger("visualizer")


def setup_chinese_font() -> Optional[str]:
    """配置中文字体，返回实际使用的字体名（找不到时返回 None）。

    优先从系统字体目录注册字体文件（Windows: msyh/simhei；macOS: PingFang）。
    """
    candidates = [
        # (字体文件路径, 字体名)
        (r"C:\Windows\Fonts\msyh.ttc", "Microsoft YaHei"),
        (r"C:\Windows\Fonts\msyh.ttf", "Microsoft YaHei"),
        (r"C:\Windows\Fonts\simhei.ttf", "SimHei"),
        (r"C:\Windows\Fonts\simsun.ttc", "SimSun"),
        (r"/System/Library/Fonts/PingFang.ttc", "PingFang SC"),
        (r"/System/Library/Fonts/STHeiti Light.ttc", "STHeiti"),
    ]
    registered: List[str] = []
    for path, name in candidates:
        if Path(path).exists():
            try:
                font_manager.fontManager.addfont(path)
                registered.append(name)
            except Exception:  # noqa: BLE001 - 单个字体失败不影响整体
                continue

    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in CHINESE_FONTS + registered:
        if name in available:
            plt.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            plt.rcParams["axes.unicode_minus"] = False
            logger.info("已配置中文字体: %s", name)
            return name
    logger.warning("未找到中文字体，图表中文可能显示为方块。候选: %s", CHINESE_FONTS)
    return None


class Visualizer:
    """生成三类图表并保存为 PNG。"""

    def __init__(self) -> None:
        try:
            plt.style.use(CHART_STYLE)
        except Exception:  # 风格不存在时退回默认
            plt.style.use("seaborn-v0_8-whitegrid")
        setup_chinese_font()  # 必须在 style 之后，否则 seaborn 会覆盖中文字体配置

    # ---------- 饼图：各语言仓库数量 ----------
    def language_pie(self, df) -> plt.Figure:
        """按语言统计仓库数，画饼图（百分比+外侧图例）。"""
        counts = df["language"].value_counts()
        fig, ax = plt.subplots(figsize=(8, 6))
        wedges, _, autotexts = ax.pie(
            counts.values,
            labels=None,
            autopct="%1.1f%%",
            startangle=90,
            pctdistance=0.75,
            textprops={"fontsize": 9},
        )
        for at in autotexts:
            at.set_color("white")
        ax.legend(
            wedges,
            [f"{k} ({v})" for k, v in counts.items()],
            title="语言",
            loc="center left",
            bbox_to_anchor=(1, 0.5),
            fontsize=9,
        )
        ax.set_title("语言分布（按仓库数量）", fontsize=14)
        ax.axis("equal")
        return fig

    # ---------- 柱状图：Top N 仓库（按今日 Star） ----------
    def top_repos_bar(self, df, n: int = TOP_REPOS_N) -> plt.Figure:
        """Top N 仓库今日 Star 柱状图（颜色渐变 + 数值标签）。"""
        data = df.nlargest(n, "stars_today") if not df.empty else df
        fig, ax = plt.subplots(figsize=(10, 6))
        if data.empty:
            ax.text(0.5, 0.5, "暂无数据", ha="center", va="center", fontsize=14)
            return fig
        values = data["stars_today"].astype(int).values
        names = data["repo_name"].str.split("/").str[-1].values
        colors = plt.cm.viridis(values / max(values.max(), 1))
        bars = ax.bar(range(len(values)), values, color=colors)
        ax.set_xticks(range(len(values)))
        ax.set_xticklabels(names, rotation=30, ha="right", fontsize=9)
        ax.set_ylabel("今日新增 Star")
        ax.set_title(f"今日 Star 增长 Top {n}", fontsize=14)
        for bar, v in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height(),
                f"{v:,}",
                ha="center", va="bottom", fontsize=8,
            )
        fig.tight_layout()
        return fig

    # ---------- 折线图：过去 7 天 Star 趋势（Top 3） ----------
    def trend_line(self, trend_df, top_n: int = TREND_TOP_N) -> plt.Figure:
        """多仓库过去 N 天 total_stars 折线图（不同颜色+标记点）。"""
        fig, ax = plt.subplots(figsize=(10, 6))
        if trend_df.empty:
            ax.text(0.5, 0.5, "暂无趋势数据", ha="center", va="center", fontsize=14)
            return fig
        # 取最后一天 total_stars 最大的 top_n 个仓库
        last_day = trend_df["crawl_date"].max()
        top = trend_df[trend_df["crawl_date"] == last_day].nlargest(top_n, "total_stars")
        colors = plt.cm.tab10.colors
        for i, repo in enumerate(top["repo_name"].unique()):
            sub = trend_df[trend_df["repo_name"] == repo].sort_values("crawl_date")
            ax.plot(
                sub["crawl_date"], sub["total_stars"],
                marker="o", markersize=5, linewidth=2,
                color=colors[i % len(colors)],
                label=repo.split("/")[-1],
            )
        ax.set_xlabel("日期")
        ax.set_ylabel("总 Star")
        ax.set_title(f"过去 {len(trend_df['crawl_date'].unique())} 天 Star 趋势 Top {top_n}", fontsize=14)
        ax.legend(fontsize=9)
        fig.autofmt_xdate(rotation=30)
        fig.tight_layout()
        return fig

    # ---------- 保存 ----------
    def save_charts(
        self, crawl_date: str, df, trend_df, out_dir: Optional[Path] = None
    ) -> List[Path]:
        """生成全部图表并保存，返回文件路径列表。"""
        out_dir = out_dir or (IMAGE_DIR / crawl_date)
        out_dir.mkdir(parents=True, exist_ok=True)

        charts = [
            ("chart1_pie.png", self.language_pie(df)),
            ("chart2_bar.png", self.top_repos_bar(df)),
            ("chart3_line.png", self.trend_line(trend_df)),
        ]
        paths: List[Path] = []
        for fname, fig in charts:
            path = out_dir / fname
            fig.savefig(path, dpi=CHART_DPI, bbox_inches="tight")
            plt.close(fig)
            logger.info("图表已保存: %s", path)
            paths.append(path)
        return paths
