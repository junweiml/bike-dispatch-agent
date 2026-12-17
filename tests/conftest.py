"""测试环境：使用独立的临时数据库，不触碰 output/bike.db，也不写入十万条订单。"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP_DB = Path(tempfile.gettempdir()) / "bike_pytest.db"
os.environ.setdefault("BIKE_DB_PATH", str(_TMP_DB))
os.environ.setdefault("BIKE_SEED_ORDERS", "0")
if _TMP_DB.exists():
    _TMP_DB.unlink()
