# Base Collector Module
# Abstract base class for all API collectors

import abc
import logging
import time
import hashlib
import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Generator
from dataclasses import dataclass, field
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


@dataclass
class CollectorConfig:
    # Configuration for a collector instance
    name: str
    base_url: str
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    rate_limit: float = 1.0  # requests per second
    timeout: int = 30
    max_retries: int = 3
    retry_backoff: float = 0.5
    headers: Dict[str, str] = field(default_factory=dict)
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CollectedData:
    # Container for collected data with metadata
    source: str
    endpoint: str
    data: Any
    collected_at: datetime
    request_id: str
    response_time_ms: float
    status_code: int
    headers: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        # Convert to dictionary for storage
        return {
            'source': self.source,
            'endpoint': self.endpoint,
            'data': self.data,
            'collected_at': self.collected_at.isoformat,
            'request_id': self.request_id,
            'response_time_ms': self.response_time_ms,
            'status_code': self.status_code,
            'headers': dict(self.headers),
            'metadata': self.metadata
        }
    
    def get_hash(self) -> str:
        # Generate hash of the data for deduplication
        data_str = json.dumps(self.data, sort_keys=True, default=str)
        return hashlib.sha256(data_str.encode).hexdigest


class RateLimiter:
    # Simple rate limiter using token bucket algorithm
    
    def __init__(self, rate: float, burst: int = 1):
        # Initialize rate limiter
        # rate: requests per second
        # burst: maximum burst size
        self.rate = rate
        self.burst = burst
        self.tokens = burst
        self.last_update = time.monotonic
        self._lock_time = 0.0
    
    def acquire(self) -> float:
        # Acquire a token, returns wait time if needed
        now = time.monotonic
        elapsed = now - self.last_update
        self.tokens = min(self.burst, self.tokens + elapsed * self.rate)
        self.last_update = now
        
        if self.tokens >= 1:
            self.tokens -= 1
            return 0.0
        
        wait_time = (1 - self.tokens) / self.rate
        return wait_time
    
    def wait(self) -> None:
        # Wait until a token is available
        wait_time = self.acquire
        if wait_time > 0:
            time.sleep(wait_time)
            self.tokens = 0


class CollectorError(Exception):
    # Base exception for collector errors
    
    def __init__(self, message: str, source: str = None, endpoint: str = None, 
                 status_code: int = None, response: Any = None):
        super.__init__(message)
        self.source = source
        self.endpoint = endpoint
        self.status_code = status_code
        self.response = response


class RateLimitError(CollectorError):
    # Raised when rate limit is exceeded
    
    def __init__(self, message: str, retry_after: float = None, **kwargs):
        super.__init__(message, **kwargs)
        self.retry_after = retry_after


class AuthenticationError(CollectorError):
    # Raised when authentication fails
    pass


class BaseCollector(abc.ABC):
    # Abstract base class for all API collectors
    # Provides common functionality for rate limiting, retries, and data collection
    
    def __init__(self, config: CollectorConfig, db_connection=None):
        # Initialize the collector
        self.config = config
        self.db = db_connection
        self.logger = logging.getLogger(f"collector.{config.name}")
        self.rate_limiter = RateLimiter(config.rate_limit)
        self.session = self._create_session
        self._request_count = 0
        self._error_count = 0
        self._last_request_time = None
    
    def _create_session(self) -> requests.Session:
        # Create a requests session with retry logic
        session = requests.Session
        
        retry_strategy = Retry(
            total=self.config.max_retries,
            backoff_factor=self.config.retry_backoff,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"]
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Set default headers
        session.headers.update({
            'User-Agent': f'ProfessorXAI-Collector/{self.config.name}/1.0',
            'Accept': 'application/json',
            **self.config.headers
        })
        
        return session
    
    def _generate_request_id(self) -> str:
        # Generate a unique request ID
        timestamp = datetime.utcnow.isoformat
        unique_str = f"{self.config.name}:{timestamp}:{self._request_count}"
        return hashlib.md5(unique_str.encode).hexdigest[:16]
    
    @abc.abstractmethod
    def authenticate(self) -> bool:
        # Authenticate with the API
        # Returns True if authentication successful
        pass
    
    @abc.abstractmethod
    def get_endpoints(self) -> List[str]:
        # Return list of available endpoints to collect from
        pass
    
    @abc.abstractmethod
    def parse_response(self, response: requests.Response, endpoint: str) -> Any:
        # Parse the API response into structured data
        pass
    
    def build_url(self, endpoint: str) -> str:
        # Build full URL from base URL and endpoint
        base = self.config.base_url.rstrip('/')
        endpoint = endpoint.lstrip('/')
        return f"{base}/{endpoint}"
    
    def build_headers(self, extra_headers: Dict[str, str] = None) -> Dict[str, str]:
        # Build request headers including authentication
        headers = dict(self.config.headers)
        if extra_headers:
            headers.update(extra_headers)
        return headers
    
    def build_params(self, extra_params: Dict[str, Any] = None) -> Dict[str, Any]:
        # Build request parameters
        params = dict(self.config.params)
        if extra_params:
            params.update(extra_params)
        return params
    
    def request(self, method: str, endpoint: str, 
                params: Dict[str, Any] = None,
                data: Any = None,
                json_data: Any = None,
                headers: Dict[str, str] = None) -> CollectedData:
        # Make an API request with rate limiting and error handling
        
        # Apply rate limiting
        self.rate_limiter.wait
        
        url = self.build_url(endpoint)
        request_headers = self.build_headers(headers)
        request_params = self.build_params(params)
        request_id = self._generate_request_id
        
        self.logger.debug(f"Request {request_id}: {method} {url}")
        
        start_time = time.monotonic
        
        try:
            response = self.session.request(
                method=method,
                url=url,
                params=request_params,
                data=data,
                json=json_data,
                headers=request_headers,
                timeout=self.config.timeout
            )
            
            response_time_ms = (time.monotonic - start_time) * 1000
            self._request_count += 1
            self._last_request_time = datetime.utcnow
            
            # Check for rate limiting
            if response.status_code == 429:
                retry_after = float(response.headers.get('Retry-After', 60))
                raise RateLimitError(
                    f"Rate limit exceeded for {endpoint}",
                    retry_after=retry_after,
                    source=self.config.name,
                    endpoint=endpoint,
                    status_code=429
                )
            
            # Check for authentication errors
            if response.status_code in (401, 403):
                raise AuthenticationError(
                    f"Authentication failed for {endpoint}",
                    source=self.config.name,
                    endpoint=endpoint,
                    status_code=response.status_code
                )
            
            # Raise for other HTTP errors
            response.raise_for_status
            
            # Parse response
            parsed_data = self.parse_response(response, endpoint)
            
            return CollectedData(
                source=self.config.name,
                endpoint=endpoint,
                data=parsed_data,
                collected_at=datetime.utcnow,
                request_id=request_id,
                response_time_ms=response_time_ms,
                status_code=response.status_code,
                headers=dict(response.headers),
                metadata={
                    'url': url,
                    'method': method,
                    'params': request_params
                }
            )
            
        except requests.exceptions.RequestException as e:
            self._error_count += 1
            self.logger.error(f"Request {request_id} failed: {e}")
            raise CollectorError(
                str(e),
                source=self.config.name,
                endpoint=endpoint
            )
    
    def get(self, endpoint: str, params: Dict[str, Any] = None, 
            headers: Dict[str, str] = None) -> CollectedData:
        # Make a GET request
        return self.request('GET', endpoint, params=params, headers=headers)
    
    def post(self, endpoint: str, data: Any = None, json_data: Any = None,
             params: Dict[str, Any] = None, headers: Dict[str, str] = None) -> CollectedData:
        # Make a POST request
        return self.request('POST', endpoint, params=params, data=data, 
                          json_data=json_data, headers=headers)
    
    def collect_all(self, endpoints: List[str] = None) -> Generator[CollectedData, None, None]:
        # Collect data from all specified endpoints
        # Yields CollectedData objects
        if endpoints is None:
            endpoints = self.get_endpoints
        
        self.logger.info(f"Starting collection from {len(endpoints)} endpoints")
        
        for endpoint in endpoints:
            try:
                data = self.get(endpoint)
                yield data
                self.logger.debug(f"Collected from {endpoint}")
            except CollectorError as e:
                self.logger.error(f"Failed to collect from {endpoint}: {e}")
                continue
    
    def save(self, data: CollectedData) -> bool:
        # Save collected data to the database
        if self.db is None:
            self.logger.warning("No database connection, skipping save")
            return False
        
        try:
            self.db.save_collected_data(data)
            return True
        except Exception as e:
            self.logger.error(f"Failed to save data: {e}")
            return False
    
    def collect_and_save(self, endpoints: List[str] = None) -> Dict[str, int]:
        # Collect from all endpoints and save to database
        # Returns statistics about the collection
        stats = {
            'total': 0,
            'success': 0,
            'failed': 0,
            'saved': 0
        }
        
        for data in self.collect_all(endpoints):
            stats['total'] += 1
            stats['success'] += 1
            
            if self.save(data):
                stats['saved'] += 1
        
        stats['failed'] = stats['total'] - stats['success']
        
        self.logger.info(f"Collection complete: {stats}")
        return stats
    
    def get_stats(self) -> Dict[str, Any]:
        # Get collector statistics
        return {
            'name': self.config.name,
            'request_count': self._request_count,
            'error_count': self._error_count,
            'last_request_time': self._last_request_time.isoformat if self._last_request_time else None,
            'rate_limit': self.config.rate_limit
        }
    
    def close(self) -> None:
        # Close the collector and cleanup resources
        self.session.close
        self.logger.info(f"Collector {self.config.name} closed")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close
        return False
