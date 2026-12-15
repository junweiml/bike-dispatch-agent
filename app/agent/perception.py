"""感知器：把站点状态与预测结果组装成快照。"""

from __future__ import annotations

from datetime import datetime

from app.agent.context import PerceptionSnapshot
from app.agent.predictor import DemandPredictor
from app.domain.repository import StationRepository


class Perception:
    def __init__(self, station_repo: StationRepository, predictor: DemandPredictor,
                 depot_stock: int = 0) -> None:
        self.station_repo = station_repo
        self.predictor = predictor
        self.depot_stock = depot_stock

    def snapshot(self, hour: datetime) -> PerceptionSnapshot:
        stations = self.station_repo.all_stations()
        capacities = {station.station_id: station.capacity for station in stations}
        positions = {station.station_id: (station.lat, station.lng) for station in stations}
        inventories = self.station_repo.inventory_map()
        forecast = {
            station.station_id: self.predictor.predict(station.station_id, hour)
            for station in stations
        }
        return PerceptionSnapshot(
            hour=hour,
            inventories=inventories,
            capacities=capacities,
            forecast=forecast,
            depot_stock=self.depot_stock,
            positions=positions,
        )