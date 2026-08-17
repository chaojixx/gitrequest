"""验证生成的日报 HTML 内容完整性。"""
import re
import sys
from pathlib import Path

html_path = Path("reports/2026-08-17/report.html")
html = html_path.read_text(encoding="utf-8")

checks = [
    "GitHub Trending 日报", "总仓库数", "chart1_pie", "chart2_bar", "chart3_line",
    "ggml-org/llama.cpp", "语言分布总结", "Python", "href=\"https://github.com/",
    "爆款仓库",
]
ok = True
for key in checks:
    found = key in html
    ok = ok and found
    print(f"{key!r:50s} -> {'OK' if found else 'MISSING'}")

# 图片相对路径存在性
for m in re.findall(r'img src="([^"]+)"', html):
    p = (html_path.parent / m).resolve()
    print(f"img {m:40s} -> exists={p.exists()}")
    ok = ok and p.exists()

print("\nREPORT VERIFY:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
