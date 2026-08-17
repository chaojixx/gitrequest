"""爬虫解析逻辑单元测试（Mock HTML，不依赖网络）。"""

import unittest

from src.crawler import Crawler, _parse_int

SAMPLE_HTML = """
<article class="Box-row">
  <h2 class="h3 lh-condensed"><a href="/langchain-ai/langchain">langchain-ai / langchain</a></h2>
  <p class="col-9 color-fg-muted my-1 pr-4">Building applications with LLMs</p>
  <span itemprop="programmingLanguage">Python</span>
  <span class="d-inline-block float-sm-right"><svg aria-label="star"></svg> 1,234 stars today</span>
  <a href="/langchain-ai/langchain/stargazers">95,000</a>
  <a href="/langchain-ai/langchain/forks">15,432</a>
</article>
<article class="Box-row">
  <h2 class="h3 lh-condensed"><a href="/vercel/next.js">vercel / next.js</a></h2>
  <span itemprop="programmingLanguage">JavaScript</span>
  <span class="d-inline-block float-sm-right"><svg aria-label="star"></svg> 2.5k stars today</span>
  <a href="/vercel/next.js/stargazers">130,456</a>
  <a href="/vercel/next.js/forks">28,000</a>
</article>
<article class="Box-row">
  <h2 class="h3 lh-condensed"><a href="/owner/with-no-desc">owner / with-no-desc</a></h2>
  <span class="d-inline-block float-sm-right"><svg aria-label="star"></svg> 120 stars today</span>
  <a href="/owner/with-no-desc/stargazers">5,000</a>
  <a href="/owner/with-no-desc/forks">100</a>
</article>
"""


class TestParseInt(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(_parse_int("1,234"), 1234)
        self.assertEqual(_parse_int("95000"), 95000)
        self.assertEqual(_parse_int(""), 0)
        self.assertEqual(_parse_int(None), 0)

    def test_suffix(self):
        self.assertEqual(_parse_int("2.5k"), 2500)
        self.assertEqual(_parse_int("1.2m"), 1_200_000)
        self.assertEqual(_parse_int("500 K"), 500_000)


class TestParser(unittest.TestCase):
    def setUp(self):
        self.crawler = Crawler()

    def test_parse_full(self):
        repos = self.crawler.parse_trending_html(SAMPLE_HTML)
        self.assertEqual(len(repos), 3)
        r0 = repos[0]
        self.assertEqual(r0["repository_name"], "langchain-ai/langchain")
        self.assertEqual(r0["author"], "langchain-ai")
        self.assertEqual(r0["description"], "Building applications with LLMs")
        self.assertEqual(r0["language"], "Python")
        self.assertEqual(r0["stars_today"], 1234)
        self.assertEqual(r0["total_stars"], 95000)
        self.assertEqual(r0["total_forks"], 15432)

    def test_k_suffix(self):
        repos = self.crawler.parse_trending_html(SAMPLE_HTML)
        self.assertEqual(repos[1]["stars_today"], 2500)

    def test_missing_fields_defaults(self):
        repos = self.crawler.parse_trending_html(SAMPLE_HTML)
        r2 = repos[2]
        self.assertEqual(r2["description"], "无描述")
        self.assertEqual(r2["language"], "Unknown")


if __name__ == "__main__":
    unittest.main()
