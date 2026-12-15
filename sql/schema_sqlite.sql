CREATE TABLE IF NOT EXISTS app_user (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT NOT NULL UNIQUE,
    password_hash  TEXT NOT NULL,
    display_name   TEXT,
    role           TEXT NOT NULL DEFAULT 'DISPATCHER'
                   CHECK (role IN ('ADMIN', 'ANALYST', 'DISPATCHER')),
    is_active      INTEGER NOT NULL DEFAULT 1,
    created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS depot (
    depot_id    TEXT PRIMARY KEY,
    depot_name  TEXT NOT NULL,
    lat         REAL NOT NULL,
    lng         REAL NOT NULL,
    stock       INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    is_active   INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS vehicle (
    vehicle_id    TEXT PRIMARY KEY,
    plate_no      TEXT NOT NULL,
    capacity      INTEGER NOT NULL CHECK (capacity > 0),
    current_load  INTEGER NOT NULL DEFAULT 0,
    depot_id      TEXT REFERENCES depot(depot_id),
    status        TEXT NOT NULL DEFAULT 'IDLE'
                  CHECK (status IN ('IDLE', 'RUNNING', 'MAINTENANCE')),
    CHECK (current_load >= 0 AND current_load <= capacity)
);

CREATE TABLE IF NOT EXISTS station (
    station_id    TEXT PRIMARY KEY,
    station_name  TEXT NOT NULL,
    grid_row      INTEGER NOT NULL,
    grid_col      INTEGER NOT NULL,
    lat           REAL NOT NULL,
    lng           REAL NOT NULL,
    capacity      INTEGER NOT NULL CHECK (capacity BETWEEN 5 AND 60),
    station_type  TEXT NOT NULL DEFAULT 'MIX'
                  CHECK (station_type IN ('RES', 'COM', 'MIX')),
    is_active     INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (grid_row, grid_col)
);

CREATE TABLE IF NOT EXISTS station_status_hourly (
    status_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    station_id     TEXT NOT NULL REFERENCES station(station_id),
    stat_hour      TEXT NOT NULL,
    departures     INTEGER NOT NULL DEFAULT 0 CHECK (departures >= 0),
    arrivals       INTEGER NOT NULL DEFAULT 0 CHECK (arrivals >= 0),
    net_flow       INTEGER GENERATED ALWAYS AS (arrivals - departures) STORED,
    inventory_est  INTEGER NOT NULL CHECK (inventory_est >= 0),
    is_empty       INTEGER NOT NULL DEFAULT 0,
    is_full        INTEGER NOT NULL DEFAULT 0,
    UNIQUE (station_id, stat_hour)
);

CREATE INDEX IF NOT EXISTS idx_status_hour ON station_status_hourly (stat_hour);

CREATE TABLE IF NOT EXISTS demand_forecast (
    forecast_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    station_id     TEXT NOT NULL REFERENCES station(station_id),
    forecast_hour  TEXT NOT NULL,
    predicted_net  REAL NOT NULL,
    model_name     TEXT NOT NULL,
    model_version  TEXT NOT NULL,
    mae            REAL,
    created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (station_id, forecast_hour, model_name)
);

CREATE TABLE IF NOT EXISTS ride_order (
    order_id          TEXT PRIMARY KEY,
    bike_id           TEXT NOT NULL,
    user_ref          TEXT,
    start_time        TEXT NOT NULL,
    end_time          TEXT NOT NULL,
    start_station_id  TEXT REFERENCES station(station_id),
    end_station_id    TEXT REFERENCES station(station_id),
    duration_min      INTEGER CHECK (duration_min > 0),
    distance_km       REAL CHECK (distance_km >= 0),
    CHECK (end_time > start_time)
);

CREATE INDEX IF NOT EXISTS idx_order_start_time ON ride_order (start_time);

CREATE TABLE IF NOT EXISTS fault_report (
    report_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    bike_id      TEXT,
    station_id   TEXT REFERENCES station(station_id),
    fault_type   TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'OPEN'
                 CHECK (status IN ('OPEN', 'RESOLVED', 'IGNORED')),
    reported_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at  TEXT
);

CREATE TABLE IF NOT EXISTS dispatch_plan (
    plan_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_date        TEXT NOT NULL,
    window_code      TEXT NOT NULL,
    vehicle_id       TEXT REFERENCES vehicle(vehicle_id),
    depot_id         TEXT REFERENCES depot(depot_id),
    algorithm        TEXT NOT NULL DEFAULT 'GA',
    random_seed      INTEGER,
    initial_load     INTEGER NOT NULL CHECK (initial_load BETWEEN 0 AND 20),
    stations_visited INTEGER NOT NULL DEFAULT 0,
    total_moved      INTEGER NOT NULL DEFAULT 0,
    objective_value  REAL,
    baseline_value   REAL,
    status           TEXT NOT NULL DEFAULT 'DRAFT'
                     CHECK (status IN ('DRAFT', 'APPROVED', 'EXECUTING', 'DONE', 'ABORTED')),
    created_at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_plan_date_window ON dispatch_plan (plan_date, window_code);

CREATE TABLE IF NOT EXISTS dispatch_task (
    task_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id      INTEGER NOT NULL REFERENCES dispatch_plan(plan_id) ON DELETE CASCADE,
    seq_no       INTEGER NOT NULL CHECK (seq_no > 0),
    station_id   TEXT NOT NULL REFERENCES station(station_id),
    action       TEXT NOT NULL CHECK (action IN ('P', 'D')),
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    load_after   INTEGER NOT NULL CHECK (load_after BETWEEN 0 AND 20),
    planned_at   TEXT,
    executed_at  TEXT,
    status       TEXT NOT NULL DEFAULT 'PENDING'
                 CHECK (status IN ('PENDING', 'DONE', 'SKIPPED', 'FAILED')),
    UNIQUE (plan_id, seq_no)
);

CREATE TABLE IF NOT EXISTS agent_run (
    run_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id         INTEGER REFERENCES dispatch_plan(plan_id) ON DELETE CASCADE,
    phase           TEXT NOT NULL
                    CHECK (phase IN ('PERCEIVE', 'DECIDE', 'ACT', 'EVALUATE')),
    input_snapshot  TEXT,
    decision        TEXT,
    score           REAL,
    duration_ms     INTEGER CHECK (duration_ms >= 0),
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_run_plan_phase ON agent_run (plan_id, phase);

CREATE TABLE IF NOT EXISTS simulation_result (
    sim_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id       INTEGER NOT NULL REFERENCES dispatch_plan(plan_id) ON DELETE CASCADE,
    scenario      TEXT NOT NULL CHECK (scenario IN ('BASELINE', 'PLAN')),
    metric_name   TEXT NOT NULL,
    metric_value  REAL NOT NULL,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (plan_id, scenario, metric_name)
);