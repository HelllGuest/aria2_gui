"""
Network Manager Module - Provides network resilience with retry logic and caching.

This module provides robust network operations with exponential backoff, jitter,
disk-based caching, and comprehensive error handling for the Advanced Aria2 GUI.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, Union
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from .logging_manager import LoggingManager
except ImportError:
    from logging_manager import LoggingManager


class NetworkManager:
    """Manages network operations with retry logic, caching, and error handling."""
    
    def __init__(
        self,
        logger: LoggingManager,
        cache_dir: Optional[Union[str, Path]] = None,
        default_timeout: float = 30.0,
        max_retries: int = 3,
        backoff_factor: float = 1.0,
        jitter: bool = True
    ):
        """
        Initialize NetworkManager.
        
        Args:
            logger: Logging manager instance
            cache_dir: Directory for disk-based cache (default: temp/aria2_cache)
            default_timeout: Default request timeout in seconds
            max_retries: Maximum number of retry attempts
            backoff_factor: Backoff factor for exponential backoff
            jitter: Whether to add jitter to backoff delays
        """
        self.logger = logger
        self.default_timeout = default_timeout
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self.jitter = jitter
        
        # Set up cache directory
        if cache_dir:
            self.cache_dir = Path(cache_dir)
        else:
            import tempfile
            self.cache_dir = Path(tempfile.gettempdir()) / "aria2_cache"
        
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Create session with retry configuration
        self.session = requests.Session()
        self._configure_session()
        
        # In-memory cache for frequently accessed data
        self._memory_cache: Dict[str, Dict[str, Any]] = {}
        self._memory_cache_ttl: Dict[str, float] = {}
        self.memory_cache_max_size = 100
        
        self.logger.debug("NetworkManager initialized", cache_dir=str(self.cache_dir))
    
    def _configure_session(self) -> None:
        """Configure the requests session with retry strategy."""
        # Configure retry strategy
        retry_strategy = Retry(
            total=self.max_retries,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"],
            backoff_factor=self.backoff_factor,
            raise_on_status=False
        )
        
        # Mount adapter with retry strategy
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        # Set default headers
        self.session.headers.update({
            'User-Agent': 'Advanced-Aria2-GUI/1.0',
            'Accept': 'application/json, */*',
            'Accept-Encoding': 'gzip, deflate'
        })
    
    def get(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
        cache_ttl: float = 0,
        use_memory_cache: bool = True
    ) -> requests.Response:
        """
        Perform GET request with retry logic and caching.
        
        Args:
            url: URL to request
            params: Query parameters
            headers: Additional headers
            timeout: Request timeout (uses default if None)
            cache_ttl: Cache TTL in seconds (0 = no cache)
            use_memory_cache: Whether to use in-memory cache for short-term caching
            
        Returns:
            requests.Response: HTTP response
            
        Raises:
            requests.RequestException: If all retry attempts fail
        """
        # Generate cache key
        cache_key = self._generate_cache_key(url, params, headers)
        
        # Check memory cache first
        if use_memory_cache and cache_ttl > 0:
            cached_response = self._get_from_memory_cache(cache_key, cache_ttl)
            if cached_response:
                self.logger.debug("Retrieved from memory cache", url=url, cache_key=cache_key[:16])
                return cached_response
        
        # Check disk cache
        if cache_ttl > 0:
            cached_response = self._get_from_disk_cache(cache_key, cache_ttl)
            if cached_response:
                self.logger.debug("Retrieved from disk cache", url=url, cache_key=cache_key[:16])
                # Store in memory cache for faster access
                if use_memory_cache:
                    self._store_in_memory_cache(cache_key, cached_response, cache_ttl)
                return cached_response
        
        # Perform request with retry logic
        response = self._perform_request_with_retry(
            method="GET",
            url=url,
            params=params,
            headers=headers,
            timeout=timeout or self.default_timeout
        )
        
        # Cache successful responses
        if cache_ttl > 0 and response.status_code == 200:
            self._store_in_disk_cache(cache_key, response, cache_ttl)
            if use_memory_cache:
                self._store_in_memory_cache(cache_key, response, cache_ttl)
        
        return response
    
    def post(
        self,
        url: str,
        data: Optional[Union[Dict[str, Any], str, bytes]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None
    ) -> requests.Response:
        """
        Perform POST request with retry logic.
        
        Args:
            url: URL to request
            data: Form data or raw data
            json: JSON data
            headers: Additional headers
            timeout: Request timeout (uses default if None)
            
        Returns:
            requests.Response: HTTP response
            
        Raises:
            requests.RequestException: If all retry attempts fail
        """
        return self._perform_request_with_retry(
            method="POST",
            url=url,
            data=data,
            json=json,
            headers=headers,
            timeout=timeout or self.default_timeout
        )
    
    def download_file(
        self,
        url: str,
        file_path: Union[str, Path],
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
        progress_callback: Optional[callable] = None,
        chunk_size: int = 8192
    ) -> bool:
        """
        Download file with retry logic and progress reporting.
        
        Args:
            url: URL to download
            file_path: Local file path to save
            headers: Additional headers
            timeout: Request timeout (uses default if None)
            progress_callback: Optional progress callback function
            chunk_size: Download chunk size in bytes
            
        Returns:
            bool: True if download successful, False otherwise
        """
        file_path = Path(file_path)
        
        try:
            # Ensure parent directory exists
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Perform request with streaming
            response = self._perform_request_with_retry(
                method="GET",
                url=url,
                headers=headers,
                timeout=timeout or self.default_timeout,
                stream=True
            )
            
            # Get total file size if available
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            # Download file in chunks
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if chunk:  # Filter out keep-alive chunks
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        # Call progress callback if provided
                        if progress_callback and total_size > 0:
                            progress = (downloaded / total_size) * 100
                            progress_callback(progress, downloaded, total_size)
            
            self.logger.info("File downloaded successfully", url=url, file_path=str(file_path), size=downloaded)
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to download file: {e}", url=url, file_path=str(file_path))
            # Clean up partial file
            if file_path.exists():
                try:
                    file_path.unlink()
                except Exception as e:
                    # Log cache cleanup errors but continue
                    print(f"Warning: Failed to clean cache file {file_path}: {e}", file=sys.stderr)
            return False
    
    def _perform_request_with_retry(
        self,
        method: str,
        url: str,
        **kwargs
    ) -> requests.Response:
        """
        Perform HTTP request with exponential backoff and jitter.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            url: URL to request
            **kwargs: Additional request arguments
            
        Returns:
            requests.Response: HTTP response
            
        Raises:
            requests.RequestException: If all retry attempts fail
        """
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                self.logger.debug(f"HTTP {method} request", url=url, attempt=attempt + 1)
                
                # Perform the request
                response = self.session.request(method, url, **kwargs)
                
                # Check for rate limiting
                if response.status_code == 429:
                    retry_after = int(response.headers.get('Retry-After', 60))
                    if attempt < self.max_retries:
                        self.logger.warning(
                            "Rate limited, waiting before retry",
                            url=url,
                            retry_after=retry_after,
                            attempt=attempt + 1
                        )
                        time.sleep(retry_after)
                        continue
                
                # Check for server errors that should be retried
                if response.status_code >= 500 and attempt < self.max_retries:
                    self.logger.warning(
                        "Server error, retrying",
                        url=url,
                        status_code=response.status_code,
                        attempt=attempt + 1
                    )
                    self._wait_with_backoff(attempt)
                    continue
                
                # Raise for other HTTP errors
                response.raise_for_status()
                
                self.logger.debug(
                    f"HTTP {method} request successful",
                    url=url,
                    status_code=response.status_code,
                    attempt=attempt + 1
                )
                return response
                
            except requests.RequestException as e:
                last_exception = e
                
                if attempt < self.max_retries:
                    self.logger.warning(
                        f"HTTP {method} request failed, retrying",
                        url=url,
                        error=str(e),
                        attempt=attempt + 1
                    )
                    self._wait_with_backoff(attempt)
                else:
                    self.logger.error(
                        f"HTTP {method} request failed after all retries",
                        url=url,
                        error=str(e),
                        total_attempts=attempt + 1
                    )
        
        # All retries exhausted
        if last_exception:
            raise last_exception
        else:
            raise requests.RequestException(f"Request failed after {self.max_retries + 1} attempts")
    
    def _wait_with_backoff(self, attempt: int) -> None:
        """
        Wait with exponential backoff and optional jitter.
        
        Args:
            attempt: Current attempt number (0-based)
        """
        # Calculate base delay
        delay = self.backoff_factor * (2 ** attempt)
        
        # Add jitter if enabled
        if self.jitter:
            jitter_amount = delay * 0.1  # 10% jitter
            secure_random = secrets.SystemRandom()
            delay += secure_random.uniform(-jitter_amount, jitter_amount)
        
        # Cap maximum delay at 60 seconds
        delay = min(delay, 60.0)
        
        self.logger.debug(f"Waiting {delay:.2f}s before retry", attempt=attempt + 1, delay=delay)
        time.sleep(delay)
    
    def _generate_cache_key(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None
    ) -> str:
        """
        Generate cache key for request.
        
        Args:
            url: Request URL
            params: Query parameters
            headers: Request headers
            
        Returns:
            str: Cache key hash
        """
        # Create cache key from URL, params, and relevant headers
        cache_data = {
            'url': url,
            'params': params or {},
            'headers': {k: v for k, v in (headers or {}).items() if k.lower() in ['authorization', 'accept']}
        }
        
        cache_string = json.dumps(cache_data, sort_keys=True)
        return hashlib.sha256(cache_string.encode()).hexdigest()
    
    def _get_from_memory_cache(self, cache_key: str, cache_ttl: float) -> Optional[requests.Response]:
        """Get response from memory cache if not expired."""
        if cache_key not in self._memory_cache:
            return None
        
        cache_time = self._memory_cache_ttl.get(cache_key, 0)
        if time.time() - cache_time > cache_ttl:
            # Expired, remove from cache
            self._memory_cache.pop(cache_key, None)
            self._memory_cache_ttl.pop(cache_key, None)
            return None
        
        return self._memory_cache[cache_key]['response']
    
    def _store_in_memory_cache(self, cache_key: str, response: requests.Response, cache_ttl: float) -> None:
        """Store response in memory cache with improved cleanup."""
        # Clean expired entries first
        self._cleanup_expired_memory_cache()
        
        # Limit cache size with more aggressive cleanup if needed
        if len(self._memory_cache) >= self.memory_cache_max_size:
            # Remove oldest 25% of entries for better performance
            cleanup_count = max(10, len(self._memory_cache) // 4)
            oldest_keys = sorted(self._memory_cache_ttl.items(), key=lambda x: x[1])[:cleanup_count]
            for key, _ in oldest_keys:
                self._memory_cache.pop(key, None)
                self._memory_cache_ttl.pop(key, None)
        
        # Store response (create a copy to avoid issues with consumed content)
        try:
            response_copy = requests.Response()
            response_copy.status_code = response.status_code
            response_copy.headers = response.headers.copy()
            response_copy._content = response.content
            response_copy.url = response.url
            
            self._memory_cache[cache_key] = {'response': response_copy}
            self._memory_cache_ttl[cache_key] = time.time()
        except Exception as e:
            self.logger.warning(f"Failed to store response in memory cache: {e}")
    
    def _cleanup_expired_memory_cache(self) -> None:
        """Clean up expired entries from memory cache."""
        try:
            current_time = time.time()
            expired_keys = []
            
            for key, cache_time in self._memory_cache_ttl.items():
                # Use a default TTL of 1 hour for cleanup
                if current_time - cache_time > 3600:
                    expired_keys.append(key)
            
            for key in expired_keys:
                self._memory_cache.pop(key, None)
                self._memory_cache_ttl.pop(key, None)
                
            if expired_keys:
                self.logger.debug(f"Cleaned up {len(expired_keys)} expired cache entries")
                
        except Exception as e:
            self.logger.warning(f"Error during memory cache cleanup: {e}")
    
    def _get_from_disk_cache(self, cache_key: str, cache_ttl: float) -> Optional[requests.Response]:
        """Get response from disk cache if not expired."""
        cache_file = self.cache_dir / f"{cache_key}.cache"
        
        if not cache_file.exists():
            return None
        
        try:
            # Check if cache is expired
            cache_age = time.time() - cache_file.stat().st_mtime
            if cache_age > cache_ttl:
                cache_file.unlink()  # Remove expired cache
                return None
            
            # Load cached response
            with open(cache_file, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)
            
            # Reconstruct response object
            response = requests.Response()
            response.status_code = cache_data['status_code']
            response.headers = cache_data['headers']
            response._content = cache_data['content']
            response.url = cache_data['url']
            
            return response
            
        except Exception as e:
            self.logger.warning(f"Failed to load cache file: {e}", cache_file=str(cache_file))
            # Remove corrupted cache file
            try:
                cache_file.unlink()
            except Exception as e:
                # Log cache cleanup errors but continue
                print(f"Warning: Failed to clean expired cache file {cache_file}: {e}", file=sys.stderr)
            return None
    
    def _store_in_disk_cache(self, cache_key: str, response: requests.Response, cache_ttl: float) -> None:
        """Store response in disk cache."""
        cache_file = self.cache_dir / f"{cache_key}.cache"
        
        try:
            # Prepare cache data
            cache_data = {
                'status_code': response.status_code,
                'headers': dict(response.headers),
                'content': response.content,
                'url': response.url,
                'cached_at': time.time()
            }
            
            # Write to cache file
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)
            
            self.logger.debug("Stored response in disk cache", cache_key=cache_key[:16], cache_file=str(cache_file))
            
        except Exception as e:
            self.logger.warning(f"Failed to store cache file: {e}", cache_file=str(cache_file))
    
    def clear_cache(self, older_than: Optional[float] = None) -> int:
        """
        Clear cache files.
        
        Args:
            older_than: Only clear files older than this many seconds (None = clear all)
            
        Returns:
            int: Number of files cleared
        """
        cleared_count = 0
        current_time = time.time()
        
        try:
            for cache_file in self.cache_dir.glob("*.cache"):
                should_clear = True
                
                if older_than is not None:
                    file_age = current_time - cache_file.stat().st_mtime
                    should_clear = file_age > older_than
                
                if should_clear:
                    try:
                        cache_file.unlink()
                        cleared_count += 1
                    except Exception as e:
                        self.logger.warning(f"Failed to clear cache file: {e}", cache_file=str(cache_file))
            
            # Clear memory cache if clearing all
            if older_than is None:
                self._memory_cache.clear()
                self._memory_cache_ttl.clear()
            
            self.logger.info(f"Cleared {cleared_count} cache files", older_than=older_than)
            
        except Exception as e:
            self.logger.error(f"Failed to clear cache: {e}")
        
        return cleared_count
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.
        
        Returns:
            Dict[str, Any]: Cache statistics
        """
        try:
            cache_files = list(self.cache_dir.glob("*.cache"))
            total_size = sum(f.stat().st_size for f in cache_files)
            
            return {
                'disk_cache_files': len(cache_files),
                'disk_cache_size_bytes': total_size,
                'disk_cache_size_mb': total_size / (1024 * 1024),
                'memory_cache_entries': len(self._memory_cache),
                'cache_directory': str(self.cache_dir)
            }
        except Exception as e:
            self.logger.warning(f"Failed to get cache stats: {e}")
            return {'error': str(e)}