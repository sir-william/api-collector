-- ProfessorXAI API Collector Database Schema
-- SQLite database schema for storing collected API data

-- Enable foreign keys
PRAGMA foreign_keys = ON;

-- API Sources table - stores information about different API endpoints
CREATE TABLE IF NOT EXISTS api_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    base_url TEXT NOT NULL,
    api_type TEXT NOT NULL CHECK (api_type IN ('REST', 'GraphQL', 'SOAP', 'WebSocket')),
    auth_type TEXT CHECK (auth_type IN ('none', 'api_key', 'oauth2', 'basic', 'bearer')),
    auth_config TEXT,  -- JSON configuration for authentication
    rate_limit_requests INTEGER DEFAULT 100,
    rate_limit_period INTEGER DEFAULT 60,  -- in seconds
    is_active BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- API Endpoints table - individual endpoints within an API source
CREATE TABLE IF NOT EXISTS api_endpoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL,
    path TEXT NOT NULL,
    method TEXT NOT NULL CHECK (method IN ('GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS')),
    description TEXT,
    parameters TEXT,  -- JSON schema for parameters
    headers TEXT,  -- JSON for required headers
    is_active BOOLEAN DEFAULT 1,
    last_collected_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (source_id) REFERENCES api_sources(id) ON DELETE CASCADE,
    UNIQUE(source_id, path, method)
);

-- Collected Data table - stores raw API responses
CREATE TABLE IF NOT EXISTS collected_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_id INTEGER NOT NULL,
    request_params TEXT,  -- JSON of request parameters used
    response_status INTEGER NOT NULL,
    response_headers TEXT,  -- JSON of response headers
    response_body TEXT,  -- Raw response body
    response_size INTEGER,  -- Size in bytes
    response_time_ms INTEGER,  -- Response time in milliseconds
    checksum TEXT,  -- MD5/SHA256 hash for deduplication
    collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE
);

-- Processed Data table - normalized/transformed data
CREATE TABLE IF NOT EXISTS processed_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    collected_data_id INTEGER NOT NULL,
    data_type TEXT NOT NULL,  -- Type of processed data
    processed_content TEXT NOT NULL,  -- JSON processed content
    metadata TEXT,  -- Additional metadata as JSON
    processing_version TEXT,  -- Version of processing logic used
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (collected_data_id) REFERENCES collected_data(id) ON DELETE CASCADE
);

-- Collection Jobs table - scheduled and manual collection tasks
CREATE TABLE IF NOT EXISTS collection_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    endpoint_id INTEGER,
    source_id INTEGER,
    job_type TEXT NOT NULL CHECK (job_type IN ('manual', 'scheduled', 'triggered')),
    schedule TEXT,  -- Cron expression for scheduled jobs
    parameters TEXT,  -- JSON parameters for the job
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'running', 'completed', 'failed', 'cancelled')),
    priority INTEGER DEFAULT 5 CHECK (priority BETWEEN 1 AND 10),
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE SET NULL,
    FOREIGN KEY (source_id) REFERENCES api_sources(id) ON DELETE SET NULL
);

-- Job Logs table - detailed logs for collection jobs
CREATE TABLE IF NOT EXISTS job_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    log_level TEXT NOT NULL CHECK (log_level IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')),
    message TEXT NOT NULL,
    details TEXT,  -- JSON additional details
    logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (job_id) REFERENCES collection_jobs(id) ON DELETE CASCADE
);

-- API Keys table - store API keys securely (encrypted in production)
CREATE TABLE IF NOT EXISTS api_keys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL,
    key_name TEXT NOT NULL,
    key_value TEXT NOT NULL,  -- Should be encrypted in production
    expires_at TIMESTAMP,
    is_active BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (source_id) REFERENCES api_sources(id) ON DELETE CASCADE
);

-- Rate Limit Tracking table - track API rate limits
CREATE TABLE IF NOT EXISTS rate_limit_tracking (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL,
    window_start TIMESTAMP NOT NULL,
    request_count INTEGER DEFAULT 0,
    FOREIGN KEY (source_id) REFERENCES api_sources(id) ON DELETE CASCADE
);

-- Data Quality Metrics table - track data quality over time
CREATE TABLE IF NOT EXISTS data_quality_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_id INTEGER NOT NULL,
    metric_date DATE NOT NULL,
    total_requests INTEGER DEFAULT 0,
    successful_requests INTEGER DEFAULT 0,
    failed_requests INTEGER DEFAULT 0,
    avg_response_time_ms REAL,
    data_completeness_score REAL,  -- 0.0 to 1.0
    duplicate_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE,
    UNIQUE(endpoint_id, metric_date)
);

-- Tags table - for categorizing and organizing data
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    color TEXT,  -- Hex color code for UI
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Data Tags junction table - many-to-many relationship
CREATE TABLE IF NOT EXISTS data_tags (
    collected_data_id INTEGER NOT NULL,
    tag_id INTEGER NOT NULL,
    tagged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (collected_data_id, tag_id),
    FOREIGN KEY (collected_data_id) REFERENCES collected_data(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
);

-- Webhooks table - for notifications and integrations
CREATE TABLE IF NOT EXISTS webhooks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    event_types TEXT NOT NULL,  -- JSON array of event types
    headers TEXT,  -- JSON custom headers
    is_active BOOLEAN DEFAULT 1,
    secret_key TEXT,  -- For webhook signature verification
    last_triggered_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_collected_data_endpoint ON collected_data(endpoint_id);
CREATE INDEX IF NOT EXISTS idx_collected_data_collected_at ON collected_data(collected_at);
CREATE INDEX IF NOT EXISTS idx_collected_data_checksum ON collected_data(checksum);
CREATE INDEX IF NOT EXISTS idx_processed_data_type ON processed_data(data_type);
CREATE INDEX IF NOT EXISTS idx_collection_jobs_status ON collection_jobs(status);
CREATE INDEX IF NOT EXISTS idx_collection_jobs_schedule ON collection_jobs(job_type, status);
CREATE INDEX IF NOT EXISTS idx_job_logs_job ON job_logs(job_id);
CREATE INDEX IF NOT EXISTS idx_rate_limit_source_window ON rate_limit_tracking(source_id, window_start);
CREATE INDEX IF NOT EXISTS idx_quality_metrics_date ON data_quality_metrics(metric_date);

-- Create triggers for updated_at timestamps
CREATE TRIGGER IF NOT EXISTS update_api_sources_timestamp
AFTER UPDATE ON api_sources
BEGIN
    UPDATE api_sources SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS update_api_endpoints_timestamp
AFTER UPDATE ON api_endpoints
BEGIN
    UPDATE api_endpoints SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS update_api_keys_timestamp
AFTER UPDATE ON api_keys
BEGIN
    UPDATE api_keys SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

CREATE TRIGGER IF NOT EXISTS update_webhooks_timestamp
AFTER UPDATE ON webhooks
BEGIN
    UPDATE webhooks SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
END;

-- Views for common queries
CREATE VIEW IF NOT EXISTS v_endpoint_stats AS
SELECT 
    e.id AS endpoint_id,
    s.name AS source_name,
    e.path,
    e.method,
    COUNT(cd.id) AS total_collections,
    AVG(cd.response_time_ms) AS avg_response_time,
    SUM(CASE WHEN cd.response_status >= 200 AND cd.response_status < 300 THEN 1 ELSE 0 END) AS successful_requests,
    MAX(cd.collected_at) AS last_collection
FROM api_endpoints e
JOIN api_sources s ON e.source_id = s.id
LEFT JOIN collected_data cd ON e.id = cd.endpoint_id
GROUP BY e.id;

CREATE VIEW IF NOT EXISTS v_recent_collections AS
SELECT 
    cd.id,
    s.name AS source_name,
    e.path,
    e.method,
    cd.response_status,
    cd.response_time_ms,
    cd.collected_at
FROM collected_data cd
JOIN api_endpoints e ON cd.endpoint_id = e.id
JOIN api_sources s ON e.source_id = s.id
ORDER BY cd.collected_at DESC
LIMIT 100;

CREATE VIEW IF NOT EXISTS v_job_summary AS
SELECT 
    status,
    COUNT(*) AS job_count,
    AVG(CASE WHEN completed_at IS NOT NULL AND started_at IS NOT NULL 
        THEN (julianday(completed_at) - julianday(started_at)) * 86400 
        ELSE NULL END) AS avg_duration_seconds
FROM collection_jobs
GROUP BY status;
