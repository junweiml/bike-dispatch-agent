"""需求预测：基线与对照模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class DemandPredictor(Protocol):
    def predict(self, station_id: str, hour: datetime) -> float: ...


class BaselinePredictor:
    """同星期同时段的历史均值，没有历史数据时返回 0。"""

    def __init__(self, history: dict[tuple[str, int, int], float] | None = None) -> None:
        self.history = history or {}

    def predict(self, station_id: str, hour: datetime) -> float:
        key = (station_id, hour.weekday(), hour.hour)
        return float(self.history.get(key, 0.0))

    def fit(self, samples: list[tuple[str, datetime, float]]) -> None:
        bucket: dict[tuple[str, int, int], list[float]] = {}
        for station_id, moment, value in samples:
            key = (station_id, moment.weekday(), moment.hour)
            bucket.setdefault(key, []).append(value)
        self.history = {key: sum(values) / len(values) for key, values in bucket.items()}


class GbdtPredictor(BaselinePredictor):
    """梯度提升对照模型，模型文件未就绪时退回基线。"""

    def __init__(self, model_path: str = "", history: dict | None = None) -> None:
        super().__init__(history)
        self.model_path = model_path
        self._model = None

    def load(self) -> bool:
        try:
            import joblib
        except ImportError:
            return False
        try:
            self._model = joblib.load(self.model_path)
            return True
        except (FileNotFoundError, OSError):
            return False

    def predict(self, station_id: str, hour: datetime) -> float:
        if self._model is None:
            return super().predict(station_id, hour)
        features = [[hour.weekday(), hour.hour]]
        return float(self._model.predict(features)[0])