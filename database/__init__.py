# Database package for API Collector
# Provides database connection, models, and utilities for storing API data

from database.connection import (
    get_connection,
    get_cursor,
    close_connection,
    init_database,
    DatabaseConnection
)

from database.models import (
    APIEndpoint,
    APICollection,
    APIRequest,
    APIResponse,
    APIHeader,
    APIParameter
)

from database.repository import (
    EndpointRepository,
    CollectionRepository,
    RequestRepository,
    ResponseRepository
)

from database.utils import (
    execute_query,
    execute_many,
    fetch_one,
    fetch_all,
    table_exists,
    create_tables,
    drop_tables,
    backup_database,
    restore_database
)

__all__ = [
    # Connection management
    'get_connection',
    'get_cursor',
    'close_connection',
    'init_database',
    'DatabaseConnection',
    
    # Models
    'APIEndpoint',
    'APICollection',
    'APIRequest',
    'APIResponse',
    'APIHeader',
    'APIParameter',
    
    # Repositories
    'EndpointRepository',
    'CollectionRepository',
    'RequestRepository',
    'ResponseRepository',
    
    # Utilities
    'execute_query',
    'execute_many',
    'fetch_one',
    'fetch_all',
    'table_exists',
    'create_tables',
    'drop_tables',
    'backup_database',
    'restore_database'
]

__version__ = '1.0.0'
__author__ = 'API Collector Team'

# Default database configuration
DEFAULT_DB_PATH = 'data/api_collector.db'
DEFAULT_BACKUP_PATH = 'data/backups/'

def initialize(db_path=None):
    # Initialize the database with all required tables
    # Args:
    #     db_path: Optional custom database path
    # Returns:
    #     DatabaseConnection instance
    path = db_path or DEFAULT_DB_PATH
    return init_database(path)

def get_repository(repo_type):
    # Factory function to get repository instances
    # Args:
    #     repo_type: Type of repository ('endpoint', 'collection', 'request', 'response')
    # Returns:
    #     Repository instance
    repositories = {
        'endpoint': EndpointRepository,
        'collection': CollectionRepository,
        'request': RequestRepository,
        'response': ResponseRepository
    }
    
    if repo_type not in repositories:
        raise ValueError(f"Unknown repository type: {repo_type}. Available: {list(repositories.keys)}")
    
    return repositories[repo_type]
