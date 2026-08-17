"""
数据采集模块 - GitHub Trending 爬虫

主数据源：https://github.com/trending/{language}?since={since}（requests + BeautifulSoup）
兜底数据源：GitHub Search API（当网页抓取失败时，例如网络受限环境）
"""

import logging
import random
import re
import time
from typing import Dict, List, Optional
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup

from config import CRAWL_CONFIG, CRAWLER_LOG

logger = logging.getLogger("crawler")

# 文件输出（crawler.log）与控制台输出；propagate 保持默认，main.py 运行时
# 消息同时进入 PIPELINE_LOG，便于集中查看
_file_handler = logging.FileHandler(str(CRAWLER_LOG), encoding="utf-8")
_file_handler.setFormatter(
    logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
)
logger.addHandler(_file_handler)
logger.setLevel(logging.INFO)

_console = logging.StreamHandler()
_console.setFormatter(logging.Formatter("[%(levelname)s] %(name)s: %(message)s"))
logger.addHandler(_console)

_NUM_RE = re.compile(r"([\d.,]+)\s*(k|m)?", re.IGNORECASE)
_LANG_RE = re.compile(r"^[A-Za-z0-9+#.\- ]*$")


def _valid_language(language: str) -> bool:
    """语言名白名单校验，防止注入 Search API 查询语法。"""
    return bool(_LANG_RE.match(language or ""))


def _parse_int(text: Optional[str]) -> int:
    """解析 '1,234' / '2.3k' / '1.2m' 形式的数字为 int。"""
    if not text:
        return 0
    m = _NUM_RE.search(text.replace(",", ""))
    if not m:
        return 0
    value = float(m.group(1))
    suffix = (m.group(2) or "").lower()
    if suffix == "k":
        value *= 1_000
    elif suffix == "m":
        value *= 1_000_000
    return int(value)


class Crawler:
    """GitHub Trending 爬虫。"""

    def __init__(self, config: Optional[Dict] = None) -> None:
        self.config = config or CRAWL_CONFIG
        self.session = requests.Session()
        self.session.headers.update({"Accept-Language": "en-US,en;q=0.9"})

    # ---------- 请求 ----------
    def _headers(self) -> Dict[str, str]:
        return {"User-Agent": random.choice(self.config["user_agents"])}

    def _get_with_retry(self, url: str) -> requests.Response:
        """GET 请求，失败重试（指数退避）。"""
        retries = self.config.get("retry", 3)
        timeout = self.config.get("timeout", 10)
        last_exc: Optional[Exception] = None
        for attempt in range(1, retries + 1):
            try:
                resp = self.session.get(url, headers=self._headers(), timeout=timeout)
                resp.raise_for_status()
                return resp
            except Exception as e:  # noqa: BLE001 - 记录所有网络异常后重试
                last_exc = e
                logger.warning("请求失败(%s) url=%s 第%d/%d次: %s",
                               type(e).__name__, url, attempt, retries, e)
                if attempt < retries:
                    time.sleep(2 ** attempt + random.uniform(0, 1))  # 指数退避
        raise RuntimeError(f"请求 {url} 重试 {retries} 次均失败: {last_exc}")

    # ---------- 解析 ----------
    @staticmethod
    def _parse_repo_card(card) -> Optional[Dict]:
        """解析单个仓库卡片（兼容新旧版 GitHub Trending 页面结构）。"""
        # 1. 仓库名：新版 h2 a / 旧版 h1.h3 a
        name_el = card.select_one("h1 a, h2 a, h3 a")
        if not name_el:
            return None
        repo_name = name_el.get_text(strip=True).replace(" ", "")
        if "/" not in repo_name:
            return None

        # 2. 描述：优先 p.color-fg-muted，其次卡片内第一个 p
        desc_el = card.select_one("p.color-fg-muted") or card.find("p")
        description = desc_el.get_text(strip=True) if desc_el else ""
        if not description:
            description = "无描述"

        # 3. 语言：可能不存在
        lang_el = card.select_one('span[itemprop="programmingLanguage"]')
        language = lang_el.get_text(strip=True) if lang_el else "Unknown"

        # 4. stars_today：svg[aria-label="star"] 的父级文本
        star_svg = card.select_one('svg[aria-label="star"]')
        stars_today_text = ""
        if star_svg and star_svg.parent:
            stars_today_text = star_svg.parent.get_text(" ", strip=True)
        m = re.search(r"([\d.,]+[km]?)\s*stars?\s*today", stars_today_text, re.IGNORECASE)
        stars_today = _parse_int(m.group(1)) if m else 0

        # 5. total_stars / total_forks
        total_stars = _parse_int(
            card.select_one('a[href$="/stargazers"]').get_text(strip=True)
            if card.select_one('a[href$="/stargazers"]') else None
        )
        total_forks = _parse_int(
            card.select_one('a[href$="/forks"]').get_text(strip=True)
            if card.select_one('a[href$="/forks"]') else None
        )

        return {
            "repository_name": repo_name,
            "author": repo_name.split("/")[0],
            "description": description,
            "language": language,
            "stars_today": stars_today,
            "total_stars": total_stars,
            "total_forks": total_forks,
        }

    def parse_trending_html(self, html: str) -> List[Dict]:
        """从 HTML 提取全部仓库卡片。"""
        soup = BeautifulSoup(html, "lxml")
        repos: List[Dict] = []
        for card in soup.select("article.Box-row"):
            repo = self._parse_repo_card(card)
            if repo:
                repos.append(repo)
        return repos

    # ---------- 采集 ----------
    def fetch_trending(self, language: str = "", since: str = "daily") -> List[Dict]:
        """抓取指定语言/时间范围的 Trending 数据。

        language 为空串表示全部语言（trending 首页）。
        """
        if not _valid_language(language):
            raise ValueError(f"非法语言名: {language!r}")
        base = self.config["base_url"].rstrip("/")
        lang_part = quote(language) if language else ""
        url = f"{base}/{lang_part}?since={since}" if language else f"{base}?since={since}"
        logger.info("开始抓取: %s", url)
        resp = self._get_with_retry(url)
        repos = self.parse_trending_html(resp.text)
        logger.info("抓取完成: %s 共 %d 个仓库", url, len(repos))
        return repos

    # ---------- 兜底：GitHub Search API ----------
    def fetch_via_api(
        self, language: str = "", since: str = "daily", max_repos: int = 25
    ) -> List[Dict]:
        """使用 GitHub Search API 作为备用数据源（网页不可达时）。

        语义近似 Trending：按最近一段时间创建、按 star 数排序。
        """
        days = {"daily": 1, "weekly": 7, "monthly": 30}.get(since, 1)
        q = f"created:>{(time.strftime('%Y-%m-%d', time.gmtime(time.time() - days * 86400)))}"
        if language:
            if not _valid_language(language):
                raise ValueError(f"非法语言名: {language!r}")
            q += f" language:{language}"
        url = "https://api.github.com/search/repositories"
        params = {"q": q, "sort": "stars", "order": "desc", "per_page": max_repos}
        logger.info("改用 API 兜底源: %s?q=%s", url, q)
        resp = self.session.get(url, params=params, headers=self._headers(), timeout=15)
        resp.raise_for_status()
        items = resp.json().get("items", [])
        repos = [
            {
                "repository_name": it["full_name"],
                "author": it["owner"]["login"],
                "description": it.get("description") or "无描述",
                "language": it.get("language") or "Unknown",
                "stars_today": 0,  # API 无法直接给当日增量，置 0
                "total_stars": it.get("stargazers_count") or 0,
                "total_forks": it.get("forks_count") or 0,
            }
            for it in items
        ]
        logger.info("API 兜底源抓取完成，共 %d 个仓库", len(repos))
        return repos

    def crawl_all(self, use_api_fallback: bool = True) -> Dict[str, List[Dict]]:
        """按配置抓取全部语言，返回 {language: [repos]}。

        use_api_fallback: 网页抓取失败时自动切到 API 兜底源。
        """
        result: Dict[str, List[Dict]] = {}
        interval = self.config.get("request_interval", 1.0)
        for lang in self.config["languages"]:
            try:
                repos = self.fetch_trending(lang, self.config.get("since", "daily"))
            except Exception as e:
                logger.error("网页抓取 %r 失败: %s", lang or "(全部)", e)
                if use_api_fallback:
                    try:
                        repos = self.fetch_via_api(lang, self.config.get("since", "daily"))
                    except Exception as api_e:
                        # 兜底也失败时不中止整个 pipeline，记录后跳过该语言
                        logger.error("API 兜底抓取 %r 也失败: %s，跳过该语言", lang or "(全部)", api_e)
                        repos = []
                else:
                    raise
            result[lang] = repos
            time.sleep(interval)  # 请求间隔，防限流
        return result


if __name__ == "__main__":
    import json

    c = Crawler()
    try:
        data = c.fetch_trending("", "daily")
    except Exception as e:
        print(f"网页抓取失败，尝试 API 兜底: {e}")
        data = c.fetch_via_api()
    print(json.dumps(data[:5], ensure_ascii=False, indent=2))
