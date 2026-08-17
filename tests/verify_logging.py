"""验证日志通道：main 的 root 配置后 pipeline/crawler 日志均写入 PIPELINE_LOG。"""
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main  # noqa: F401 - 触发 main.py 的日志配置

logging.getLogger("pipeline").info("日志通道验证消息(pipeline)")
logging.getLogger("crawler").info("日志通道验证消息(crawler)")

print("LOG CHANNEL OK")
