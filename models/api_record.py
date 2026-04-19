# API Record Model for api-collector
# Defines the data model and database schema for storing API records

import sqlite3
import json
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict
from enum import Enum


class HttpMethod(Enum):
    # HTTP methods enumeration
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"


class ApiStatus(Enum):
    # API status enumeration
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    EXPERIMENTAL = "experimental"
    DISABLED = "disabled"


@dataclass
class ApiRecord:
    # Represents a single API endpoint record
    
    # Required fields
    endpoint: str
    method: str
    
    # Optional fields with defaults
    id: Optional[int] = None
    name: str = 
    description: str = 
    base_url: str = 
    version: str = "v1"
    status: str = ApiStatus.ACTIVE.value
    
    # Request details
    headers: Dict[str, str] = field(default_factory=dict)
    query_params: Dict[str, Any] = field(default_factory=dict)
    request_body: Optional[Dict[str, Any]] = None
    content_type: str = "application/json"
    
    # Response details
    response_schema: Optional[Dict[str, Any]] = None
    response_example: Optional[Dict[str, Any]] = None
    status_codes: Dict[int, str] = field(default_factory=dict)
    
    # Authentication
    auth_type: str = "none"  # none, api_key, bearer, basic, oauth2
    auth_config: Dict[str, Any] = field(default_factory=dict)
    
    # Rate limiting
    rate_limit: Optional[int] = None
    rate_limit_period: str = "minute"  # second, minute, hour, day
    
    # Metadata
    tags: List[str] = field(default_factory=list)
    category: str = 
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    def __post_init__(self):
        # Initialize timestamps if not provided
        if self.created_at is None:
            self.created_at = datetime.utcnow.isoformat
        if self.updated_at is None:
            self.updated_at = datetime.utcnow.isoformat
    
    def to_dict(self) -> Dict[str, Any]:
        # Convert record to dictionary
        return asdict(self)
    
    def to_json(self) -> str:
        # Convert record to JSON string
        return json.dumps(self.to_dict, indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ApiRecord":
        # Create ApiRecord from dictionary
        return cls(**data)
    
    @classmethod
    def from_json(cls, json_str: str) -> "ApiRecord":
        # Create ApiRecord from JSON string
        return cls.from_dict(json.loads(json_str))
    
    def get_full_url(self) -> str:
        # Get the complete URL for this endpoint
        base = self.base_url.rstrip("/")
        endpoint = self.endpoint if self.endpoint.startswith("/") else f"/{self.endpoint}"
        return f"{base}{endpoint}"
    
    def update_timestamp(self):
        # Update the updated_at timestamp
        self.updated_at = datetime.utcnow.isoformat


class ApiRecordRepository:
    # Repository for managing API records in SQLite database
    
    SCHEMA = "
    -- API Records table
    CREATE TABLE IF NOT EXISTS api_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        endpoint TEXT NOT NULL,
        method TEXT NOT NULL,
        name TEXT DEFAULT ,
        description TEXT DEFAULT ,
        base_url TEXT DEFAULT ,
        version TEXT DEFAULT 'v1',
        status TEXT DEFAULT 'active',
        headers TEXT DEFAULT '{}',
        query_params TEXT DEFAULT '{}',
        request_body TEXT,
        content_type TEXT DEFAULT 'application/json',
        response_schema TEXT,
        response_example TEXT,
        status_codes TEXT DEFAULT '{}',
        auth_type TEXT DEFAULT 'none',
        auth_config TEXT DEFAULT '{}',
        rate_limit INTEGER,
        rate_limit_period TEXT DEFAULT 'minute',
        tags TEXT DEFAULT ,
        category TEXT DEFAULT ,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE(endpoint, method, base_url)
    );
    
    -- Index for faster lookups
    CREATE INDEX IF NOT EXISTS idx_api_records_endpoint ON api_records(endpoint);
    CREATE INDEX IF NOT EXISTS idx_api_records_method ON api_records(method);
    CREATE INDEX IF NOT EXISTS idx_api_records_status ON api_records(status);
    CREATE INDEX IF NOT EXISTS idx_api_records_category ON api_records(category);
    CREATE INDEX IF NOT EXISTS idx_api_records_base_url ON api_records(base_url);
    
    -- Tags table for normalized tag storage
    CREATE TABLE IF NOT EXISTS tags (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL
    );
    
    -- Junction table for API records and tags
    CREATE TABLE IF NOT EXISTS api_record_tags (
        api_record_id INTEGER NOT NULL,
        tag_id INTEGER NOT NULL,
        PRIMARY KEY (api_record_id, tag_id),
        FOREIGN KEY (api_record_id) REFERENCES api_records(id) ON DELETE CASCADE,
        FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
    );
    
    -- Collections table for grouping APIs
    CREATE TABLE IF NOT EXISTS collections (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        description TEXT DEFAULT ,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    
    -- Junction table for collections and API records
    CREATE TABLE IF NOT EXISTS collection_apis (
        collection_id INTEGER NOT NULL,
        api_record_id INTEGER NOT NULL,
        position INTEGER DEFAULT 0,
        PRIMARY KEY (collection_id, api_record_id),
        FOREIGN KEY (collection_id) REFERENCES collections(id) ON DELETE CASCADE,
        FOREIGN KEY (api_record_id) REFERENCES api_records(id) ON DELETE CASCADE
    );
    
    -- Request history table
    CREATE TABLE IF NOT EXISTS request_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        api_record_id INTEGER,
        request_url TEXT NOT NULL,
        request_method TEXT NOT NULL,
        request_headers TEXT DEFAULT '{}',
        request_body TEXT,
        response_status INTEGER,
        response_headers TEXT DEFAULT '{}',
        response_body TEXT,
        response_time_ms INTEGER,
        executed_at TEXT NOT NULL,
        FOREIGN KEY (api_record_id) REFERENCES api_records(id) ON DELETE SET NULL
    );
    
    CREATE INDEX IF NOT EXISTS idx_request_history_api_record ON request_history(api_record_id);
    CREATE INDEX IF NOT EXISTS idx_request_history_executed_at ON request_history(executed_at);
    "
    
    def __init__(self, db_path: str = "api_collector.db"):
        # Initialize repository with database path
        self.db_path = db_path
        self._init_db
    
    def _init_db(self):
        # Initialize database with schema
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(self.SCHEMA)
            conn.commit
    
    def _get_connection(self) -> sqlite3.Connection:
        # Get database connection with row factory
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _serialize_json_fields(self, record: ApiRecord) -> Dict[str, Any]:
        # Serialize JSON fields for database storage
        data = record.to_dict
        json_fields = [
            "headers", "query_params", "request_body", "response_schema",
            "response_example", "status_codes", "auth_config", "tags"
        ]
        for field in json_fields:
            if data.get(field) is not None:
                data[field] = json.dumps(data[field])
        return data
    
    def _deserialize_json_fields(self, row: sqlite3.Row) -> Dict[str, Any]:
        # Deserialize JSON fields from database
        data = dict(row)
        json_fields = [
            "headers", "query_params", "request_body", "response_schema",
            "response_example", "status_codes", "auth_config", "tags"
        ]
        for field in json_fields:
            if data.get(field):
                try:
                    data[field] = json.loads(data[field])
                except json.JSONDecodeError:
                    data[field] = None
        return data
    
    def create(self, record: ApiRecord) -> int:
        # Create a new API record
        data = self._serialize_json_fields(record)
        del data["id"]  # Remove id for auto-increment
        
        columns = ", ".join(data.keys)
        placeholders = ", ".join(["?" for _ in data])
        
        with self._get_connection as conn:
            cursor = conn.execute(
                f"INSERT INTO api_records ({columns}) VALUES ({placeholders})",
                list(data.values)
            )
            conn.commit
            return cursor.lastrowid
    
    def get_by_id(self, record_id: int) -> Optional[ApiRecord]:
        # Get API record by ID
        with self._get_connection as conn:
            cursor = conn.execute(
                "SELECT * FROM api_records WHERE id = ?",
                (record_id,)
            )
            row = cursor.fetchone
            if row:
                data = self._deserialize_json_fields(row)
                return ApiRecord.from_dict(data)
            return None
    
    def get_all(self, limit: int = 100, offset: int = 0) -> List[ApiRecord]:
        # Get all API records with pagination
        with self._get_connection as conn:
            cursor = conn.execute(
                "SELECT * FROM api_records ORDER BY updated_at DESC LIMIT ? OFFSET ?",
                (limit, offset)
            )
            records = 
            for row in cursor.fetchall:
                data = self._deserialize_json_fields(row)
                records.append(ApiRecord.from_dict(data))
            return records
    
    def search(
        self,
        query: str = ,
        method: Optional[str] = None,
        status: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        limit: int = 100
    ) -> List[ApiRecord]:
        # Search API records with filters
        conditions = 
        params = 
        
        if query:
            conditions.append(
                "(endpoint LIKE ? OR name LIKE ? OR description LIKE ?)"
            )
            query_param = f"%{query}%"
            params.extend([query_param, query_param, query_param])
        
        if method:
            conditions.append("method = ?")
            params.append(method.upper)
        
        if status:
            conditions.append("status = ?")
            params.append(status)
        
        if category:
            conditions.append("category = ?")
            params.append(category)
        
        if tags:
            tag_conditions = 
            for tag in tags:
                tag_conditions.append("tags LIKE ?")
                params.append(f'%"{tag}"%')
            conditions.append(f"({' OR '.join(tag_conditions)})")
        
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        
        with self._get_connection as conn:
            cursor = conn.execute(
                f"SELECT * FROM api_records WHERE {where_clause} ORDER BY updated_at DESC LIMIT ?",
                params + [limit]
            )
            records = 
            for row in cursor.fetchall:
                data = self._deserialize_json_fields(row)
                records.append(ApiRecord.from_dict(data))
            return records
    
    def update(self, record: ApiRecord) -> bool:
        # Update an existing API record
        if record.id is None:
            return False
        
        record.update_timestamp
        data = self._serialize_json_fields(record)
        record_id = data.pop("id")
        
        set_clause = ", ".join([f"{k} = ?" for k in data.keys])
        
        with self._get_connection as conn:
            cursor = conn.execute(
                f"UPDATE api_records SET {set_clause} WHERE id = ?",
                list(data.values) + [record_id]
            )
            conn.commit
            return cursor.rowcount > 0
    
    def delete(self, record_id: int) -> bool:
        # Delete an API record
        with self._get_connection as conn:
            cursor = conn.execute(
                "DELETE FROM api_records WHERE id = ?",
                (record_id,)
            )
            conn.commit
            return cursor.rowcount > 0
    
    def get_categories(self) -> List[str]:
        # Get all unique categories
        with self._get_connection as conn:
            cursor = conn.execute(
                "SELECT DISTINCT category FROM api_records WHERE category !=  ORDER BY category"
            )
            return [row[0] for row in cursor.fetchall]
    
    def get_tags(self) -> List[str]:
        # Get all unique tags
        with self._get_connection as conn:
            cursor = conn.execute("SELECT name FROM tags ORDER BY name")
            return [row[0] for row in cursor.fetchall]
    
    def count(self) -> int:
        # Get total count of API records
        with self._get_connection as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM api_records")
            return cursor.fetchone[0]
    
    def export_all(self) -> str:
        # Export all records as JSON
        records = self.get_all(limit=10000)
        return json.dumps([r.to_dict for r in records], indent=2)
    
    def import_records(self, json_data: str) -> int:
        # Import records from JSON
        records_data = json.loads(json_data)
        count = 0
        for data in records_data:
            data.pop("id", None)  # Remove id for new insert
            record = ApiRecord.from_dict(data)
            try:
                self.create(record)
                count += 1
            except sqlite3.IntegrityError:
                # Skip duplicates
                pass
        return count


# Convenience function to get default repository instance
_default_repository: Optional[ApiRecordRepository] = None


def get_repository(db_path: str = "api_collector.db") -> ApiRecordRepository:
    # Get or create default repository instance
    global _default_repository
    if _default_repository is None:
        _default_repository = ApiRecordRepository(db_path)
    return _default_repository
