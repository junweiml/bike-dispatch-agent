import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
SQL_DIR = BASE_DIR / "sql"

DB_PATH = os.environ.get("BIKE_DB_PATH", str(BASE_DIR / "output" / "bike.db"))
DB_URL = os.environ.get("BIKE_DB_URL", "")

WINDOWS = ("AM", "MID", "PM")
DEFAULT_WINDOW = "AM"

VEHICLE_ID = "V01"
VEHICLE_CAPACITY = 20
DEPOT_ID = "D01"
DEPOT_STOCK = 40

TOP_STATIONS = 20
LOW_RATIO = 0.35
HIGH_RATIO = 0.75

GA_POPULATION = 60
GA_GENERATIONS = 200
GA_CROSSOVER = 0.85
GA_MUTATION = 0.12
GA_ELITE = 2