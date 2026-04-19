# Utils package for API Collector
# Provides utility functions and helpers for the application

from utils.helpers import (
    generate_uuid,
    get_timestamp,
    hash_string,
    sanitize_filename,
    truncate_string,
    parse_url,
    is_valid_url,
    format_bytes,
    retry_with_backoff,
    chunk_list,
    flatten_dict,
    deep_merge,
    safe_json_loads,
    mask_sensitive_data
)

from utils.validators import (
    validate_api_key,
    validate_endpoint,
    validate_request_body,
    validate_response,
    validate_config
)

from utils.formatters import (
    format_json,
    format_xml,
    format_headers,
    format_curl_command,
    format_timestamp,
    format_duration
)

__all__ = [
    # Helpers
    'generate_uuid',
    'get_timestamp',
    'hash_string',
    'sanitize_filename',
    'truncate_string',
    'parse_url',
    'is_valid_url',
    'format_bytes',
    'retry_with_backoff',
    'chunk_list',
    'flatten_dict',
    'deep_merge',
    'safe_json_loads',
    'mask_sensitive_data',
    # Validators
    'validate_api_key',
    'validate_endpoint',
    'validate_request_body',
    'validate_response',
    'validate_config',
    # Formatters
    'format_json',
    'format_xml',
    'format_headers',
    'format_curl_command',
    'format_timestamp',
    'format_duration'
]

__version__ = '1.0.0'
