-- API Collector Database Schema
-- SQLite database for storing collected API data

-- Table for storing API endpoints
CREATE TABLE IF NOT EXISTS api_endpoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    base_url TEXT NOT NULL,
    description TEXT,
    auth_type TEXT DEFAULT 'none',
    auth_credentials TEXT,
    rate_limit INTEGER DEFAULT 60,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT 1,
    UNIQUE(name)
);

-- Table for storing API requests
CREATE TABLE IF NOT EXISTS api_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_id INTEGER NOT NULL,
    method TEXT NOT NULL DEFAULT 'GET',
    path TEXT NOT NULL,
    headers TEXT,
    query_params TEXT,
    body TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE
);

-- Table for storing API responses
CREATE TABLE IF NOT EXISTS api_responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    status_code INTEGER NOT NULL,
    headers TEXT,
    body TEXT,
    response_time_ms INTEGER,
    collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (request_id) REFERENCES api_requests(id) ON DELETE CASCADE
);

-- Table for storing collection schedules
CREATE TABLE IF NOT EXISTS collection_schedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_id INTEGER NOT NULL,
    request_id INTEGER,
    cron_expression TEXT NOT NULL,
    is_enabled BOOLEAN DEFAULT 1,
    last_run TIMESTAMP,
    next_run TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE,
    FOREIGN KEY (request_id) REFERENCES api_requests(id) ON DELETE SET NULL
);

-- Table for storing collected data
CREATE TABLE IF NOT EXISTS collected_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_id INTEGER NOT NULL,
    request_id INTEGER,
    data_type TEXT NOT NULL,
    data_key TEXT,
    data_value TEXT,
    raw_json TEXT,
    collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE,
    FOREIGN KEY (request_id) REFERENCES api_requests(id) ON DELETE SET NULL
);

-- Table for storing error logs
CREATE TABLE IF NOT EXISTS error_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_id INTEGER,
    request_id INTEGER,
    error_type TEXT NOT NULL,
    error_message TEXT NOT NULL,
    stack_trace TEXT,
    occurred_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE SET NULL,
    FOREIGN KEY (request_id) REFERENCES api_requests(id) ON DELETE SET NULL
);

-- Table for storing API metrics
CREATE TABLE IF NOT EXISTS api_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_id INTEGER NOT NULL,
    date DATE NOT NULL,
    total_requests INTEGER DEFAULT 0,
    successful_requests INTEGER DEFAULT 0,
    failed_requests INTEGER DEFAULT 0,
    avg_response_time_ms REAL,
    min_response_time_ms INTEGER,
    max_response_time_ms INTEGER,
    total_data_collected INTEGER DEFAULT 0,
    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE,
    UNIQUE(endpoint_id, date)
);

-- Table for storing webhook configurations
CREATE TABLE IF NOT EXISTS webhooks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    secret TEXT,
    events TEXT NOT NULL,
    is_enabled BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(name)
);

-- Table for storing data transformations
CREATE TABLE IF NOT EXISTS transformations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    transform_type TEXT NOT NULL,
    transform_config TEXT NOT NULL,
    output_format TEXT DEFAULT 'json',
    is_enabled BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE
);

-- Indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_api_responses_request_id ON api_responses(request_id);
CREATE INDEX IF NOT EXISTS idx_api_responses_collected_at ON api_responses(collected_at);
CREATE INDEX IF NOT EXISTS idx_collected_data_endpoint_id ON collected_data(endpoint_id);
CREATE INDEX IF NOT EXISTS idx_collected_data_collected_at ON collected_data(collected_at);
CREATE INDEX IF NOT EXISTS idx_collected_data_data_key ON collected_data(data_key);
CREATE INDEX IF NOT EXISTS idx_error_logs_occurred_at ON error_logs(occurred_at);
CREATE INDEX IF NOT EXISTS idx_api_metrics_date ON api_metrics(date);
CREATE INDEX IF NOT EXISTS idx_collection_schedules_next_run ON collection_schedules(next_run);

-- Trigger to update updated_at on api_endpoints
CREATE TRIGGER IF NOT EXISTS update_api_endpoints_timestamp
AFTER UPDATE ON api_endpoints
BEGIN
    UPDATE api_endpoints SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;
