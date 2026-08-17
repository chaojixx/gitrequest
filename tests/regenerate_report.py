"""用现有数据库数据重新生成报告并验证图表路径。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.analyzer import Analyzer
from src.database import Database
from src.report import ReportGenerator
from src.visualizer import Visualizer

date = "2026-08-17"
db = Database()
analyzer = Analyzer(db)
analysis = analyzer.analyze(date)
analysis["table_rows"] = db.get_trending_by_date(date).to_dict("records")

df = db.get_trending_by_date(date)
viz = Visualizer()
chart_paths = viz.save_charts(date, df, analysis["trend_data"])

report_path = ReportGenerator().generate_report(analysis, chart_paths, since="daily")
print("report:", report_path)

# 验证
html = report_path.read_text(encoding="utf-8")
import re
ok = True
for m in re.findall(r'img src="([^"]+)"', html):
    p = (report_path.parent / m).resolve()
    exists = p.exists()
    ok = ok and exists
    print(f"img {m} -> exists={exists}")
print("VERIFY:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
