"""
全局配置文件 - GitHub Trending 自动化分析工具
"""

from pathlib import Path

# ============ 基础路径 ============
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
REPORT_DIR = BASE_DIR / "reports"
IMAGE_DIR = BASE_DIR / "static" / "images"
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

for _d in (DATA_DIR, LOG_DIR, REPORT_DIR, IMAGE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "trending.db"
CRAWLER_LOG = LOG_DIR / "crawler.log"
PIPELINE_LOG = LOG_DIR / "pipeline.log"

# ============ 爬虫配置 ============
CRAWL_CONFIG = {
    # 空字符串代表"全部语言"（即 trending 首页）
    "languages": ["", "Python", "JavaScript", "Go", "Java", "C++", "TypeScript", "Rust"],
    "since": "daily",            # daily | weekly | monthly
    "retry": 3,                  # 失败重试次数
    "timeout": 10,               # 请求超时（秒）
    "request_interval": 1.0,     # 两次请求间隔（秒），防限流
    "user_agents": [             # User-Agent 轮换池
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    ],
    "base_url": "https://github.com/trending",
}

# ============ 分析配置 ============
VIRAL_THRESHOLD = 1000          # stars_today > 阈值 判定为爆款仓库
TOP_REPOS_N = 10                # 柱状图 Top N
TREND_DAYS = 7                  # 趋势分析窗口（天）
TREND_TOP_N = 3                 # 折线图 Top N 仓库

# ============ 可视化配置 ============
CHART_DPI = 300
CHART_STYLE = "seaborn-v0_8-whitegrid"
# 中文字体候选（Windows 优先 Microsoft YaHei，其次 SimHei；macOS PingFang）
CHINESE_FONTS = ["Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC", "WenQuanYi Zen Hei"]

# ============ 定时任务 ============
SCHEDULE_TIME = "00:00"         # 每天定时执行（schedule 库按服务器本地时间）

# ============ Web 界面 ============
WEB_TITLE = "📊 GitHub Trending 分析平台"
