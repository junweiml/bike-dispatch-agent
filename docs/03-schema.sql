CREATE TABLE IF NOT EXISTS app_user (
    user_id        BIGSERIAL PRIMARY KEY,
    username       VARCHAR(32)  NOT NULL UNIQUE,
    password_hash  VARCHAR(128) NOT NULL,
    display_name   VARCHAR(32),
    role           VARCHAR(16)  NOT NULL DEFAULT 'DISPATCHER'
                   CHECK (role IN ('ADMIN', 'ANALYST', 'DISPATCHER')),
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS depot (
    depot_id    VARCHAR(16) PRIMARY KEY,
    depot_name  VARCHAR(64) NOT NULL,
    lat         NUMERIC(9,6) NOT NULL,
    lng         NUMERIC(9,6) NOT NULL,
    stock       SMALLINT NOT NULL DEFAULT 0 CHECK (stock >= 0),
    is_active   BOOLEAN  NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS vehicle (
    vehicle_id    VARCHAR(16) PRIMARY KEY,
    plate_no      VARCHAR(16) NOT NULL,
    capacity      SMALLINT NOT NULL CHECK (capacity > 0),
    current_load  SMALLINT NOT NULL DEFAULT 0,
    depot_id      VARCHAR(16) REFERENCES depot(depot_id),
    status        VARCHAR(16) NOT NULL DEFAULT 'IDLE'
                  CHECK (status IN ('IDLE', 'RUNNING', 'MAINTENANCE')),
    CONSTRAINT chk_load_within_capacity
        CHECK (current_load >= 0 AND current_load <= capacity)
);

CREATE TABLE IF NOT EXISTS station (
    station_id    VARCHAR(16) PRIMARY KEY,
    station_name  VARCHAR(64) NOT NULL,
    grid_row      SMALLINT NOT NULL,
    grid_col      SMALLINT NOT NULL,
    lat           NUMERIC(9,6) NOT NULL,
    lng           NUMERIC(9,6) NOT NULL,
    capacity      SMALLINT NOT NULL CHECK (capacity BETWEEN 5 AND 60),
    station_type  VARCHAR(8) NOT NULL DEFAULT 'MIX'
                  CHECK (station_type IN ('RES', 'COM', 'MIX')),
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_station_grid UNIQUE (grid_row, grid_col)
);

CREATE TABLE IF NOT EXISTS station_status_hourly (
    status_id      BIGSERIAL PRIMARY KEY,
    station_id     VARCHAR(16) NOT NULL REFERENCES station(station_id),
    stat_hour      TIMESTAMP   NOT NULL,
    departures     INTEGER     NOT NULL DEFAULT 0 CHECK (departures >= 0),
    arrivals       INTEGER     NOT NULL DEFAULT 0 CHECK (arrivals >= 0),
    net_flow       INTEGER     GENERATED ALWAYS AS (arrivals - departures) STORED,
    inventory_est  SMALLINT    NOT NULL CHECK (inventory_est >= 0),
    is_empty       BOOLEAN     NOT NULL DEFAULT FALSE,
    is_full        BOOLEAN     NOT NULL DEFAULT FALSE,
    CONSTRAINT uq_status_station_hour UNIQUE (station_id, stat_hour)
);

CREATE INDEX IF NOT EXISTS idx_status_hour ON station_status_hourly (stat_hour);

CREATE TABLE IF NOT EXISTS demand_forecast (
    forecast_id    BIGSERIAL PRIMARY KEY,
    station_id     VARCHAR(16) NOT NULL REFERENCES station(station_id),
    forecast_hour  TIMESTAMP   NOT NULL,
    predicted_net  NUMERIC(6,2) NOT NULL,
    model_name     VARCHAR(32) NOT NULL,
    model_version  VARCHAR(16) NOT NULL,
    mae            NUMERIC(6,2),
    created_at     TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_forecast UNIQUE (station_id, forecast_hour, model_name)
);

CREATE TABLE IF NOT EXISTS ride_order (
    order_id          VARCHAR(32) PRIMARY KEY,
    bike_id           VARCHAR(32) NOT NULL,
    user_ref          CHAR(16),
    start_time        TIMESTAMP   NOT NULL,
    end_time          TIMESTAMP   NOT NULL,
    start_station_id  VARCHAR(16) REFERENCES station(station_id),
    end_station_id    VARCHAR(16) REFERENCES station(station_id),
    duration_min      SMALLINT    CHECK (duration_min > 0),
    distance_km       NUMERIC(6,3) CHECK (distance_km >= 0),
    CONSTRAINT chk_order_time CHECK (end_time > start_time)
);

CREATE INDEX IF NOT EXISTS idx_order_start_time ON ride_order (start_time);

CREATE TABLE IF NOT EXISTS fault_report (
    report_id    BIGSERIAL PRIMARY KEY,
    bike_id      VARCHAR(32),
    station_id   VARCHAR(16) REFERENCES station(station_id),
    fault_type   VARCHAR(32) NOT NULL,
    status       VARCHAR(16) NOT NULL DEFAULT 'OPEN'
                 CHECK (status IN ('OPEN', 'RESOLVED', 'IGNORED')),
    reported_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at  TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dispatch_plan (
    plan_id          BIGSERIAL PRIMARY KEY,
    plan_date        DATE        NOT NULL,
    window_code      VARCHAR(8)  NOT NULL,
    vehicle_id       VARCHAR(16) REFERENCES vehicle(vehicle_id),
    depot_id         VARCHAR(16) REFERENCES depot(depot_id),
    algorithm        VARCHAR(32) NOT NULL DEFAULT 'GA',
    random_seed      INTEGER,
    initial_load     SMALLINT NOT NULL CHECK (initial_load BETWEEN 0 AND 20),
    stations_visited SMALLINT NOT NULL DEFAULT 0,
    total_moved      SMALLINT NOT NULL DEFAULT 0,
    objective_value  NUMERIC(10,2),
    baseline_value   NUMERIC(10,2),
    status           VARCHAR(16) NOT NULL DEFAULT 'DRAFT'
                     CHECK (status IN ('DRAFT', 'APPROVED', 'EXECUTING', 'DONE', 'ABORTED')),
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_plan_date_window ON dispatch_plan (plan_date, window_code);

CREATE TABLE IF NOT EXISTS dispatch_task (
    task_id      BIGSERIAL PRIMARY KEY,
    plan_id      BIGINT   NOT NULL REFERENCES dispatch_plan(plan_id) ON DELETE CASCADE,
    seq_no       SMALLINT NOT NULL CHECK (seq_no > 0),
    station_id   VARCHAR(16) NOT NULL REFERENCES station(station_id),
    action       CHAR(1)  NOT NULL CHECK (action IN ('P', 'D')),
    quantity     SMALLINT NOT NULL CHECK (quantity > 0),
    load_after   SMALLINT NOT NULL CHECK (load_after BETWEEN 0 AND 20),
    planned_at   TIMESTAMP,
    executed_at  TIMESTAMP,
    status       VARCHAR(16) NOT NULL DEFAULT 'PENDING'
                 CHECK (status IN ('PENDING', 'DONE', 'SKIPPED', 'FAILED')),
    CONSTRAINT uq_task_seq UNIQUE (plan_id, seq_no)
);

CREATE TABLE IF NOT EXISTS agent_run (
    run_id          BIGSERIAL PRIMARY KEY,
    plan_id         BIGINT REFERENCES dispatch_plan(plan_id) ON DELETE CASCADE,
    phase           VARCHAR(16) NOT NULL
                    CHECK (phase IN ('PERCEIVE', 'DECIDE', 'ACT', 'EVALUATE')),
    input_snapshot  JSONB,
    decision        JSONB,
    score           NUMERIC(10,4),
    duration_ms     INTEGER CHECK (duration_ms >= 0),
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_run_plan_phase ON agent_run (plan_id, phase);

CREATE TABLE IF NOT EXISTS simulation_result (
    sim_id        BIGSERIAL PRIMARY KEY,
    plan_id       BIGINT NOT NULL REFERENCES dispatch_plan(plan_id) ON DELETE CASCADE,
    scenario      VARCHAR(16) NOT NULL CHECK (scenario IN ('BASELINE', 'PLAN')),
    metric_name   VARCHAR(32) NOT NULL,
    metric_value  NUMERIC(10,2) NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_sim_metric UNIQUE (plan_id, scenario, metric_name)
);