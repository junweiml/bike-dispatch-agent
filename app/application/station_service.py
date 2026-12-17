"""站点应用服务：站点实时概览。"""

from __future__ import annotations

from app.config import HIGH_RATIO, LOW_RATIO
from app.domain.repository import StationRepository


class StationService:
    def __init__(self, station_repo: StationRepository) -> None:
        self.station_repo = station_repo

    def overview(self) -> list[dict]:
        inventory = self.station_repo.inventory_map()
        items = []
        for station in self.station_repo.all_stations():
            stock = inventory.get(station.station_id, 0)
            floor = int(station.capacity * LOW_RATIO)
            ceiling = int(station.capacity * HIGH_RATIO)
            items.append({
                "station_id": station.station_id,
                "station_name": station.station_name,
                "station_type": station.station_type.value,
                "capacity": station.capacity,
                "inventory": stock,
                "ratio": round(stock / station.capacity, 3) if station.capacity else 0.0,
                "is_empty": stock < floor,
                "is_full": stock > ceiling,
                "row": station.grid_row,
                "col": station.grid_col,
                "lat": station.lat,
                "lng": station.lng,
            })
        return items

    def summary(self) -> dict:
        items = self.overview()
        return {
            "total": len(items),
            "empty": sum(1 for item in items if item["is_empty"]),
            "full": sum(1 for item in items if item["is_full"]),
            "bikes": sum(item["inventory"] for item in items),
            "capacity": sum(item["capacity"] for item in items),
        }