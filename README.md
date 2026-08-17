# 🔥 GitHub Trending 自动化分析工具

每日自动抓取 [GitHub Trending](https://github.com/trending) 热门开源项目数据，存入 SQLite，
通过数据分析生成可视化 HTML 日报，并提供 Streamlit Web 界面交互查询。

## ✨ 功能特性

- **数据采集**：抓取 Trending 多语言 / 多时间范围（daily / weekly / monthly），请求失败自动重试（指数退避）+ User-Agent 轮换
- **兜底数据源**：`github.com` 网页不可达时自动切换到 GitHub Search API，保证流程可跑通
- **数据存储**：SQLite 双表结构（`repositories` + `daily_snapshots`），`(repo_id, crawl_date)` 联合唯一去重，同日重复爬取自动覆盖更新
- **数据分析**：日增长率、语言热度排名、爆款仓库识别（今日 Star > 1000）、7 天趋势、增长率 Top 10
- **可视化报告**：matplotlib + seaborn 生成饼图 / 柱状图 / 折线图（300dpi PNG，自动配置中文字体），Jinja2 渲染可排序 HTML 日报
- **Web 界面**：Streamlit 提供日期 / 语言筛选、统计摘要、图表、CSV 导出、仓库历史趋势
- **定时任务**：schedule 库每天 UTC 0:00 自动执行

## 📁 项目结构

```
├── main.py                 # 主入口（Pipeline + 定时任务）
├── config.py               # 全局配置
├── src/
│   ├── crawler.py          # 爬虫（requests + BeautifulSoup + API 兜底）
│   ├── database.py         # SQLite 存储
│   ├── analyzer.py         # 数据分析
│   ├── visualizer.py       # 图表生成（matplotlib）
│   └── report.py           # HTML 报告（Jinja2）
├── web/app.py              # Streamlit Web 界面
├── templates/report.html   # 日报模板
├── static/                 # CSS 与图表输出
├── data/trending.db        # SQLite 数据库（自动生成）
├── logs/                   # 爬虫与 Pipeline 日志
├── reports/{date}/         # 生成的 HTML 日报
└── tests/                  # 单元 / 集成测试
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 立即执行一次完整流程

```bash
python main.py --run-now
```

可选参数：

```bash
# 只抓指定语言
python main.py --run-now --language Python

# 指定时间范围
python main.py --run-now --since weekly

# 禁用 API 兜底（强制网页抓取）
python main.py --run-now --no-api-fallback

# 指定日期（用于补历史数据）
python main.py --run-now --date 2026-08-17
```

### 3. 补历史数据（示例/演示用）

数据库需要至少 7 天历史数据才能展示趋势图，可运行（使用 GitHub Search API，注意有速率限制）：

```bash
python scripts/generate_history.py --days 7
```

### 4. 定时任务（每天 UTC 0:00）

```bash
python main.py --schedule
```

### 5. Web 界面

```bash
streamlit run web/app.py
```

### 6. 运行测试

```bash
python -m unittest discover tests -v
```

## 📄 报告输出

- HTML 日报：`reports/{date}/report.html`
- 图表 PNG：`static/images/{date}/chart*.png`（300dpi）
- 日志：`logs/crawler.log`、`logs/pipeline.log`

## ⚙️ 配置说明（config.py）

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `CRAWL_CONFIG["languages"]` | 抓取的语言列表（空串 = 全部） | `["", "Python", "JavaScript", "Go", ...]` |
| `CRAWL_CONFIG["since"]` | 时间范围 | `daily` |
| `CRAWL_CONFIG["retry"]` | 失败重试次数 | `3` |
| `VIRAL_THRESHOLD` | 爆款判定阈值（今日 Star） | `1000` |
| `TREND_DAYS` | 趋势分析窗口（天） | `7` |
| `SCHEDULE_TIME` | 定时执行时间（UTC） | `00:00` |

## ⚠️ 常见问题

- **github.com 无法访问**：程序会自动切换到 GitHub Search API 兜底源（数据语义略有差异：
  API 源按"近期创建 + Star 排序"，且无法提供当日新增 Star）。
  如需完整 Trending 数据，请在可正常访问 github.com 的网络环境运行。
- **中文图表乱码**：程序会自动探测 `Microsoft YaHei` / `SimHei` 等中文字体，
  若系统无中文字体需自行安装。
- **GitHub 页面结构变化**：爬虫兼容新旧两种页面结构，并记录解析日志，便于排查。
