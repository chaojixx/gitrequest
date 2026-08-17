"""
数据存储模块 - SQLite 持久化

表结构：
- repositories:      仓库主表（repo_name 唯一）
- daily_snapshots:   每日快照（repo_id + crawl_date 联合唯一，重复爬取时覆盖更新）
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Dict, List, Optional

import pandas as pd

from config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS repositories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repo_name TEXT UNIQUE NOT NULL,        -- "owner/repo"
    author TEXT NOT NULL,
    description TEXT,
    language TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS daily_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repo_id INTEGER NOT NULL,
    crawl_date DATE NOT NULL,
    total_stars INTEGER DEFAULT 0,
    total_forks INTEGER DEFAULT 0,
    stars_today INTEGER DEFAULT 0,          -- 今日新增Star数
    rank INTEGER,                           -- 当日排名
    FOREIGN KEY (repo_id) REFERENCES repositories(id),
    UNIQUE(repo_id, crawl_date)
);

CREATE INDEX IF NOT EXISTS idx_snapshots_date ON daily_snapshots(crawl_date);
CREATE INDEX IF NOT EXISTS idx_snapshots_repo ON daily_snapshots(repo_id);
CREATE INDEX IF NOT EXISTS idx_repos_language ON repositories(language);
"""


class Database:
    """SQLite 数据库操作封装。每个公共方法使用独立连接，线程安全。"""

    def __init__(self, db_path: str = str(DB_PATH)) -> None:
        self.db_path = db_path
        self._init_schema()

    # ---------- 内部工具 ----------
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")  # 避免与 Web 并发写时 database is locked
        return conn

    def _init_schema(self) -> None:
        with self._connection() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connection(self):
        """上下文管理器：自动提交/回滚并关闭连接。"""
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _get_or_create_repo(self, conn: sqlite3.Connection, repo: Dict) -> int:
        """按 repo_name 取仓库 id，不存在则插入，返回 id。"""
        cur = conn.execute(
            "SELECT id FROM repositories WHERE repo_name = ?",
            (repo["repository_name"],),
        )
        row = cur.fetchone()
        if row:
            return row["id"]
        cur = conn.execute(
            "INSERT INTO repositories (repo_name, author, description, language) "
            "VALUES (?, ?, ?, ?)",
            (
                repo["repository_name"],
                repo.get("author", repo["repository_name"].split("/")[0]),
                repo.get("description", "无描述"),
                repo.get("language", "Unknown"),
            ),
        )
        return cur.lastrowid

    # ---------- 写入 ----------
    def save_trending_data(self, repos: List[Dict], crawl_date: Optional[str] = None) -> int:
        """批量保存当日爬取数据。返回本次实际写入（新建或更新）的快照记录数。

        repos: 爬虫输出的仓库字典列表，字段含 repository_name/description/
               language/stars_today/total_stars/total_forks，可带可选 rank。
        """
        if not repos:
            return 0
        crawl_date = crawl_date or datetime.now(timezone.utc).date().isoformat()
        inserted = 0
        with self._connection() as conn:
            for rank, repo in enumerate(repos, start=1):
                repo_id = self._get_or_create_repo(conn, repo)
                total_stars = int(repo.get("total_stars") or 0)
                total_forks = int(repo.get("total_forks") or 0)
                stars_today = int(repo.get("stars_today") or 0)
                rank_val = repo.get("rank") or rank
                cur = conn.execute(
                    "INSERT INTO daily_snapshots "
                    "(repo_id, crawl_date, total_stars, total_forks, stars_today, rank) "
                    "VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(repo_id, crawl_date) DO UPDATE SET "
                    "total_stars=excluded.total_stars, "
                    "total_forks=excluded.total_forks, "
                    "stars_today=excluded.stars_today, "
                    "rank=excluded.rank",
                    (repo_id, crawl_date, total_stars, total_forks, stars_today, rank_val),
                )
                inserted += cur.rowcount if cur.rowcount is not None and cur.rowcount > 0 else 0
        return inserted

    def count_daily_repos(self, crawl_date: Optional[str] = None) -> int:
        """某日已存储的仓库数（用于去重验证）。"""
        crawl_date = crawl_date or datetime.now(timezone.utc).date().isoformat()
        with self._connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM daily_snapshots WHERE crawl_date = ?",
                (crawl_date,),
            ).fetchone()
            return row["c"]

    # ---------- 查询 ----------
    def get_repo_history(self, repo_name: str, days: int = 30) -> pd.DataFrame:
        """某个仓库最近 days 天的快照历史（含 total_stars/stars_today 等）。"""
        sql = """
            SELECT r.repo_name, r.author, r.language, s.crawl_date,
                   s.total_stars, s.total_forks, s.stars_today, s.rank
            FROM daily_snapshots s
            JOIN repositories r ON r.id = s.repo_id
            WHERE r.repo_name = ?
            ORDER BY s.crawl_date DESC
            LIMIT ?
        """
        with self._connection() as conn:
            return pd.read_sql_query(sql, conn, params=(repo_name, days))

    def get_trending_by_date(
        self, crawl_date: str, language: Optional[str] = None
    ) -> pd.DataFrame:
        """某日快照，可按语言过滤，按 stars_today 降序。"""
        sql = """
            SELECT r.repo_name, r.author, r.description, r.language,
                   s.total_stars, s.total_forks, s.stars_today, s.rank
            FROM daily_snapshots s
            JOIN repositories r ON r.id = s.repo_id
            WHERE s.crawl_date = ?
        """
        params: List = [crawl_date]
        if language:
            sql += " AND r.language = ?"
            params.append(language)
        sql += " ORDER BY s.stars_today DESC, s.total_stars DESC"
        with self._connection() as conn:
            return pd.read_sql_query(sql, conn, params=params)

    def get_language_ranking(self, crawl_date: str) -> pd.DataFrame:
        """某日语言热度排名：各语言仓库数、总 Star、占比。"""
        sql = """
            SELECT r.language,
                   COUNT(*) AS repo_count,
                   SUM(s.total_stars) AS total_stars
            FROM daily_snapshots s
            JOIN repositories r ON r.id = s.repo_id
            WHERE s.crawl_date = ?
            GROUP BY r.language
            ORDER BY total_stars DESC
        """
        with self._connection() as conn:
            df = pd.read_sql_query(sql, conn, params=(crawl_date,))
        if not df.empty:
            df["share"] = df["repo_count"] / df["repo_count"].sum()
        return df

    def get_dates(self) -> List[str]:
        """已采集的日期列表（倒序）。"""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT crawl_date FROM daily_snapshots ORDER BY crawl_date DESC"
            ).fetchall()
            return [r["crawl_date"] for r in rows]

    def get_available_languages(self) -> List[str]:
        """数据中出现的语言列表（去重）。"""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT language FROM repositories WHERE language IS NOT NULL "
                "AND language != '' ORDER BY language"
            ).fetchall()
            return [r["language"] for r in rows]
