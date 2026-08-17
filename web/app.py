"""
Web 界面 - Streamlit 交互查询平台

运行：streamlit run web/app.py
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import WEB_TITLE  # noqa: E402
from src.analyzer import Analyzer  # noqa: E402
from src.database import Database  # noqa: E402
from src.visualizer import Visualizer  # noqa: E402

st.set_page_config(page_title=WEB_TITLE, layout="wide")
st.title(WEB_TITLE)

db = Database()
analyzer = Analyzer(db)
visualizer = Visualizer()

dates = db.get_dates()
if not dates:
    st.warning("数据库暂无数据。请先运行 `python main.py --run-now` 采集数据。")
    st.stop()

# ---------- 侧边栏筛选 ----------
st.sidebar.header("🔍 筛选条件")
default_date = dates[0]
selected_date = st.sidebar.selectbox("选择日期", dates, index=0)

languages = ["全部"] + db.get_available_languages()
selected_language = st.sidebar.selectbox("语言", languages)

# ---------- 加载数据 ----------
df = db.get_trending_by_date(selected_date)
if selected_language != "全部":
    df = df[df["language"] == selected_language]

if df.empty:
    st.info("该日期/语言下暂无数据。")
    st.stop()

# ---------- 统计摘要 ----------
col1, col2, col3, col4 = st.columns(4)
col1.metric("仓库总数", len(df))
col2.metric("总 Star", int(df["total_stars"].sum()))
col3.metric("今日新增 Star", int(df["stars_today"].sum()))
col4.metric("爆款仓库", int((df["stars_today"] > 1000).sum()))

# ---------- 数据表格 + 导出 ----------
st.subheader("📈 热门仓库")
st.dataframe(df, use_container_width=True, hide_index=True)

csv = df.to_csv(index=False).encode("utf-8-sig")
st.download_button("⬇️ 导出 CSV", data=csv, file_name=f"trending_{selected_date}.csv",
                   mime="text/csv")

# ---------- 图表 ----------
st.subheader("📊 图表分析")
tab1, tab2, tab3 = st.tabs(["语言分布", "Top 10 仓库", "趋势折线"])

with tab1:
    st.pyplot(visualizer.language_pie(df))
with tab2:
    st.pyplot(visualizer.top_repos_bar(df))
with tab3:
    trend = analyzer.get_trend_data(selected_date)
    if trend.empty:
        st.info("暂无趋势数据（需至少 2 天的历史数据）。")
    else:
        st.pyplot(visualizer.trend_line(trend))

# ---------- 仓库历史 ----------
st.subheader("🕘 仓库历史趋势")
repo_options = df["repo_name"].tolist()
selected_repo = st.selectbox("选择仓库查看历史", repo_options)
if selected_repo:
    hist = db.get_repo_history(selected_repo, days=30)
    st.line_chart(hist.set_index("crawl_date")[["total_stars", "stars_today"]])
