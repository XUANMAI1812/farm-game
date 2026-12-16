import sys
from pathlib import Path

# Cho phép test import world, config... như khi chạy từ thư mục server/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
