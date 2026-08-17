"""数据库模块集成测试（使用临时 SQLite 文件）。"""

import os
import tempfile
import unittest

from src.database import Database

SAMPLE_REPOS = [
    {"repository_name": "langchain-ai/langchain", "author": "langchain-ai",
     "description": "LLM framework", "language": "Python",
     "stars_today": 1234, "total_stars": 95000, "total_forks": 15432},
    {"repository_name": "vercel/next.js", "author": "vercel",
     "description": "React framework", "language": "JavaScript",
     "stars_today": 2500, "total_stars": 130456, "total_forks": 28000},
    {"repository_name": "golang/go", "author": "golang",
     "description": "Go language", "language": "Go",
     "stars_today": 300, "total_stars": 120000, "total_forks": 18000},
]


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.db = Database(self.tmp.name)

    def tearDown(self):
        os.unlink(self.tmp.name)

    def test_save_and_count(self):
        n = self.db.save_trending_data(SAMPLE_REPOS, "2026-08-17")
        self.assertEqual(n, 3)
        self.assertEqual(self.db.count_daily_repos("2026-08-17"), 3)

    def test_upsert_no_duplicate(self):
        self.db.save_trending_data(SAMPLE_REPOS, "2026-08-17")
        # 同日重复爬取：更新而非新增
        updated = [dict(SAMPLE_REPOS[0], stars_today=9999, total_stars=100000)]
        self.db.save_trending_data(updated, "2026-08-17")
        self.assertEqual(self.db.count_daily_repos("2026-08-17"), 3)
        hist = self.db.get_repo_history("langchain-ai/langchain", days=30)
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist.iloc[0]["total_stars"], 100000)

    def test_repo_history_days(self):
        self.db.save_trending_data(SAMPLE_REPOS, "2026-08-17")
        hist = self.db.get_repo_history("langchain-ai/langchain", days=30)
        self.assertEqual(hist.iloc[0]["repo_name"], "langchain-ai/langchain")
        self.assertEqual(hist.iloc[0]["crawl_date"], "2026-08-17")

    def test_trending_by_date_and_language(self):
        self.db.save_trending_data(SAMPLE_REPOS, "2026-08-17")
        all_df = self.db.get_trending_by_date("2026-08-17")
        self.assertEqual(len(all_df), 3)
        py_df = self.db.get_trending_by_date("2026-08-17", "Python")
        self.assertEqual(len(py_df), 1)
        self.assertEqual(py_df.iloc[0]["repo_name"], "langchain-ai/langchain")

    def test_language_ranking(self):
        self.db.save_trending_data(SAMPLE_REPOS, "2026-08-17")
        df = self.db.get_language_ranking("2026-08-17")
        self.assertEqual(len(df), 3)
        total_share = df["share"].sum()
        self.assertAlmostEqual(total_share, 1.0, places=6)

    def test_dates_and_languages(self):
        self.db.save_trending_data(SAMPLE_REPOS, "2026-08-17")
        self.db.save_trending_data(SAMPLE_REPOS[:2], "2026-08-16")
        self.assertEqual(self.db.get_dates(), ["2026-08-17", "2026-08-16"])
        langs = self.db.get_available_languages()
        self.assertIn("Python", langs)


if __name__ == "__main__":
    unittest.main()
