# Database utilities for API Collector
# Handles SQLite database operations for storing API data

import sqlite3
import json
import os
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from contextlib import contextmanager

# Default database path
DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'api_collector.db')


class DatabaseManager:
    # Manages SQLite database connections and operations
    
    def __init__(self, db_path: str = None):
        # Initialize database manager with optional custom path
        self.db_path = db_path or DEFAULT_DB_PATH
        self._ensure_data_directory
        self._init_database
    
    def _ensure_data_directory(self):
        # Create data directory if it doesn't exist
        data_dir = os.path.dirname(self.db_path)
        if data_dir and not os.path.exists(data_dir):
            os.makedirs(data_dir)
    
    @contextmanager
    def get_connection(self):
        # Context manager for database connections
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit
        except Exception as e:
            conn.rollback
            raise e
        finally:
            conn.close
    
    def _init_database(self):
        # Initialize database with required tables
        with self.get_connection as conn:
            cursor = conn.cursor
            
            # API endpoints table
            cursor.execute('
                CREATE TABLE IF NOT EXISTS api_endpoints (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    base_url TEXT NOT NULL,
                    description TEXT,
                    auth_type TEXT DEFAULT 'none',
                    auth_config TEXT,
                    headers TEXT,
                    rate_limit INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active INTEGER DEFAULT 1,
                    UNIQUE(name)
                )
            ')
            
            # API requests table
            cursor.execute('
                CREATE TABLE IF NOT EXISTS api_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    endpoint_id INTEGER NOT NULL,
                    method TEXT NOT NULL DEFAULT 'GET',
                    path TEXT NOT NULL,
                    params TEXT,
                    body TEXT,
                    headers TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE
                )
            ')
            
            # API responses table
            cursor.execute('
                CREATE TABLE IF NOT EXISTS api_responses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id INTEGER NOT NULL,
                    status_code INTEGER NOT NULL,
                    headers TEXT,
                    body TEXT,
                    response_time_ms INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (request_id) REFERENCES api_requests(id) ON DELETE CASCADE
                )
            ')
            
            # Collections table for organizing endpoints
            cursor.execute('
                CREATE TABLE IF NOT EXISTS collections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ')
            
            # Collection-endpoint mapping table
            cursor.execute('
                CREATE TABLE IF NOT EXISTS collection_endpoints (
                    collection_id INTEGER NOT NULL,
                    endpoint_id INTEGER NOT NULL,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (collection_id, endpoint_id),
                    FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE,
                    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE
                )
            ')
            
            # Scheduled tasks table
            cursor.execute('
                CREATE TABLE IF NOT EXISTS scheduled_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    endpoint_id INTEGER NOT NULL,
                    request_config TEXT NOT NULL,
                    schedule_cron TEXT NOT NULL,
                    is_active INTEGER DEFAULT 1,
                    last_run TIMESTAMP,
                    next_run TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE
                )
            ')
            
            # API keys/credentials table (encrypted storage recommended)
            cursor.execute('
                CREATE TABLE IF NOT EXISTS api_credentials (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    endpoint_id INTEGER NOT NULL,
                    credential_type TEXT NOT NULL,
                    credential_key TEXT NOT NULL,
                    credential_value TEXT NOT NULL,
                    is_encrypted INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (endpoint_id) REFERENCES api_endpoints(id) ON DELETE CASCADE
                )
            ')
            
            # Create indexes for better query performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_requests_endpoint ON api_requests(endpoint_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_responses_request ON api_responses(request_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_responses_created ON api_responses(created_at)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_endpoints_active ON api_endpoints(is_active)')
    
    # Endpoint operations
    
    def add_endpoint(self, name: str, base_url: str, description: str = None,
                     auth_type: str = 'none', auth_config: dict = None,
                     headers: dict = None, rate_limit: int = 0) -> int:
        # Add a new API endpoint
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('
                INSERT INTO api_endpoints (name, base_url, description, auth_type, 
                                          auth_config, headers, rate_limit)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ', (
                name, base_url, description, auth_type,
                json.dumps(auth_config) if auth_config else None,
                json.dumps(headers) if headers else None,
                rate_limit
            ))
            return cursor.lastrowid
    
    def get_endpoint(self, endpoint_id: int) -> Optional[Dict[str, Any]]:
        # Get endpoint by ID
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('SELECT * FROM api_endpoints WHERE id = ?', (endpoint_id,))
            row = cursor.fetchone
            if row:
                return self._row_to_dict(row)
            return None
    
    def get_endpoint_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        # Get endpoint by name
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('SELECT * FROM api_endpoints WHERE name = ?', (name,))
            row = cursor.fetchone
            if row:
                return self._row_to_dict(row)
            return None
    
    def list_endpoints(self, active_only: bool = True) -> List[Dict[str, Any]]:
        # List all endpoints
        with self.get_connection as conn:
            cursor = conn.cursor
            if active_only:
                cursor.execute('SELECT * FROM api_endpoints WHERE is_active = 1 ORDER BY name')
            else:
                cursor.execute('SELECT * FROM api_endpoints ORDER BY name')
            return [self._row_to_dict(row) for row in cursor.fetchall]
    
    def update_endpoint(self, endpoint_id: int, **kwargs) -> bool:
        # Update endpoint fields
        allowed_fields = {'name', 'base_url', 'description', 'auth_type', 
                         'auth_config', 'headers', 'rate_limit', 'is_active'}
        updates = {k: v for k, v in kwargs.items if k in allowed_fields}
        
        if not updates:
            return False
        
        # Serialize JSON fields
        if 'auth_config' in updates and updates['auth_config'] is not None:
            updates['auth_config'] = json.dumps(updates['auth_config'])
        if 'headers' in updates and updates['headers'] is not None:
            updates['headers'] = json.dumps(updates['headers'])
        
        updates['updated_at'] = datetime.now.isoformat
        
        set_clause = ', '.join(f'{k} = ?' for k in updates.keys)
        values = list(updates.values) + [endpoint_id]
        
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute(f'UPDATE api_endpoints SET {set_clause} WHERE id = ?', values)
            return cursor.rowcount > 0
    
    def delete_endpoint(self, endpoint_id: int) -> bool:
        # Delete endpoint and related data
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('DELETE FROM api_endpoints WHERE id = ?', (endpoint_id,))
            return cursor.rowcount > 0
    
    # Request operations
    
    def log_request(self, endpoint_id: int, method: str, path: str,
                    params: dict = None, body: Any = None, headers: dict = None) -> int:
        # Log an API request
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('
                INSERT INTO api_requests (endpoint_id, method, path, params, body, headers)
                VALUES (?, ?, ?, ?, ?, ?)
            ', (
                endpoint_id, method.upper, path,
                json.dumps(params) if params else None,
                json.dumps(body) if body else None,
                json.dumps(headers) if headers else None
            ))
            return cursor.lastrowid
    
    def log_response(self, request_id: int, status_code: int, headers: dict = None,
                     body: Any = None, response_time_ms: int = None) -> int:
        # Log an API response
        with self.get_connection as conn:
            cursor = conn.cursor
            
            # Handle body serialization
            body_str = None
            if body is not None:
                if isinstance(body, (dict, list)):
                    body_str = json.dumps(body)
                else:
                    body_str = str(body)
            
            cursor.execute('
                INSERT INTO api_responses (request_id, status_code, headers, body, response_time_ms)
                VALUES (?, ?, ?, ?, ?)
            ', (
                request_id, status_code,
                json.dumps(headers) if headers else None,
                body_str,
                response_time_ms
            ))
            return cursor.lastrowid
    
    def get_request_history(self, endpoint_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        # Get request history for an endpoint
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('
                SELECT r.*, resp.status_code, resp.response_time_ms
                FROM api_requests r
                LEFT JOIN api_responses resp ON r.id = resp.request_id
                WHERE r.endpoint_id = ?
                ORDER BY r.created_at DESC
                LIMIT ?
            ', (endpoint_id, limit))
            return [self._row_to_dict(row) for row in cursor.fetchall]
    
    # Collection operations
    
    def create_collection(self, name: str, description: str = None) -> int:
        # Create a new collection
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('
                INSERT INTO collections (name, description)
                VALUES (?, ?)
            ', (name, description))
            return cursor.lastrowid
    
    def add_to_collection(self, collection_id: int, endpoint_id: int) -> bool:
        # Add endpoint to collection
        with self.get_connection as conn:
            cursor = conn.cursor
            try:
                cursor.execute('
                    INSERT INTO collection_endpoints (collection_id, endpoint_id)
                    VALUES (?, ?)
                ', (collection_id, endpoint_id))
                return True
            except sqlite3.IntegrityError:
                return False
    
    def get_collection_endpoints(self, collection_id: int) -> List[Dict[str, Any]]:
        # Get all endpoints in a collection
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('
                SELECT e.* FROM api_endpoints e
                JOIN collection_endpoints ce ON e.id = ce.endpoint_id
                WHERE ce.collection_id = ?
                ORDER BY e.name
            ', (collection_id,))
            return [self._row_to_dict(row) for row in cursor.fetchall]
    
    def list_collections(self) -> List[Dict[str, Any]]:
        # List all collections
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('SELECT * FROM collections ORDER BY name')
            return [self._row_to_dict(row) for row in cursor.fetchall]
    
    # Credential operations
    
    def store_credential(self, endpoint_id: int, credential_type: str,
                        credential_key: str, credential_value: str,
                        is_encrypted: bool = False) -> int:
        # Store API credential
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('
                INSERT OR REPLACE INTO api_credentials 
                (endpoint_id, credential_type, credential_key, credential_value, is_encrypted)
                VALUES (?, ?, ?, ?, ?)
            ', (endpoint_id, credential_type, credential_key, credential_value, int(is_encrypted)))
            return cursor.lastrowid
    
    def get_credentials(self, endpoint_id: int) -> List[Dict[str, Any]]:
        # Get credentials for an endpoint
        with self.get_connection as conn:
            cursor = conn.cursor
            cursor.execute('
                SELECT * FROM api_credentials WHERE endpoint_id = ?
            ', (endpoint_id,))
            return [self._row_to_dict(row) for row in cursor.fetchall]
    
    # Statistics and analytics
    
    def get_endpoint_stats(self, endpoint_id: int) -> Dict[str, Any]:
        # Get statistics for an endpoint
        with self.get_connection as conn:
            cursor = conn.cursor
            
            # Total requests
            cursor.execute('
                SELECT COUNT(*) as total_requests FROM api_requests WHERE endpoint_id = ?
            ', (endpoint_id,))
            total_requests = cursor.fetchone['total_requests']
            
            # Response stats
            cursor.execute('
                SELECT 
                    COUNT(*) as total_responses,
                    AVG(response_time_ms) as avg_response_time,
                    MIN(response_time_ms) as min_response_time,
                    MAX(response_time_ms) as max_response_time
                FROM api_responses resp
                JOIN api_requests req ON resp.request_id = req.id
                WHERE req.endpoint_id = ?
            ', (endpoint_id,))
            response_stats = dict(cursor.fetchone)
            
            # Status code distribution
            cursor.execute('
                SELECT status_code, COUNT(*) as count
                FROM api_responses resp
                JOIN api_requests req ON resp.request_id = req.id
                WHERE req.endpoint_id = ?
                GROUP BY status_code
            ', (endpoint_id,))
            status_distribution = {row['status_code']: row['count'] for row in cursor.fetchall}
            
            return {
                'total_requests': total_requests,
                'response_stats': response_stats,
                'status_distribution': status_distribution
            }
    
    # Utility methods
    
    def _row_to_dict(self, row: sqlite3.Row) -> Dict[str, Any]:
        # Convert sqlite3.Row to dictionary with JSON parsing
        result = dict(row)
        
        # Parse JSON fields
        json_fields = ['auth_config', 'headers', 'params', 'body']
        for field in json_fields:
            if field in result and result[field]:
                try:
                    result[field] = json.loads(result[field])
                except (json.JSONDecodeError, TypeError):
                    pass
        
        return result
    
    def vacuum(self):
        # Optimize database by running VACUUM
        with self.get_connection as conn:
            conn.execute('VACUUM')
    
    def backup(self, backup_path: str):
        # Create a backup of the database
        with self.get_connection as conn:
            backup_conn = sqlite3.connect(backup_path)
            conn.backup(backup_conn)
            backup_conn.close


# Convenience functions for quick access

_default_db = None

def get_db -> DatabaseManager:
    # Get or create default database manager instance
    global _default_db
    if _default_db is None:
        _default_db = DatabaseManager
    return _default_db

def init_db(db_path: str = None) -> DatabaseManager:
    # Initialize database with custom path
    global _default_db
    _default_db = DatabaseManager(db_path)
    return _default_db
