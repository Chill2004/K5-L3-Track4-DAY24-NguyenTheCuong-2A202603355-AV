"""Nạp gói robot từ thư mục bài lab khi chạy pytest."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
