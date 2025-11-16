"""
Configuration utilities for Advanced Aria2 GUI.

Version: 1.0
Author: Anoop Kumar
License: MIT

Environment variables:
- ARIA2_RPC_LISTEN_ALL: "true"/"false" (default: false)
- ARIA2_RPC_SECRET: secret string (default: auto-generated)
- ARIA2_RPC_PORT: RPC port number (default: 6800)
- ARIA2_DOWNLOAD_DIR: Default download directory (default: auto-detected)
- ARIA2_LOG_LEVEL: Logging level (debug, info, warn, error) (default: info)
- ARIA2_LOG_FILE: Log file path (optional)
- ARIA2_NETWORK_TIMEOUT: Network timeout in seconds (default: 30)
- ARIA2_MAX_RETRIES: Maximum retry attempts (default: 3)
- ARIA2_CACHE_TTL: Cache TTL in seconds (default: 3600)
- ARIA2_OVERWRITE_FILES: "true"/"false" - Skip file conflict dialogs (default: false)
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from typing import List, Optional


def _env_bool(name: str, default: bool) -> bool:
    """Parse environment variable as boolean with input sanitization."""
    val = os.getenv(name)
    if val is None:
        return default
    
    # Sanitize input - limit length and remove dangerous characters
    val = val.strip()[:10]  # Limit length
    if not val.replace('-', '').replace('_', '').isalnum():
        return default  # Only allow alphanumeric, dash, underscore
    
    val_lower = val.lower()
    if val_lower in {"1", "true", "yes", "on"}:
        return True
    elif val_lower in {"0", "false", "no", "off"}:
        return False
    else:
        return default  # Invalid value, return default


def _env_int(name: str, default: int, min_val: int = None, max_val: int = None) -> int:
    """Parse environment variable as integer with bounds checking."""
    val = os.getenv(name)
    if val is None:
        return default
    
    try:
        # Sanitize input - limit length and ensure it's numeric
        val = val.strip()[:10]  # Limit length
        if not val.lstrip('-').isdigit():
            return default
            
        parsed_val = int(val)
        
        # Apply bounds checking if specified
        if min_val is not None and parsed_val < min_val:
            return default
        if max_val is not None and parsed_val > max_val:
            return default
            
        return parsed_val
    except (ValueError, OverflowError):
        return default


def _env_string(name: str, default: str = "", max_length: int = 1000, allowed_chars: str = None) -> str:
    """Parse environment variable as string with sanitization."""
    val = os.getenv(name)
    if val is None:
        return default
    
    # Basic sanitization
    val = val.strip()[:max_length]  # Limit length
    
    # If the stripped value is empty and default is None, return None
    if not val and default is None:
        return None
    
    # Check allowed characters if specified
    if allowed_chars is not None:
        if not all(c in allowed_chars for c in val):
            return default
    
    # Remove null bytes and other control characters
    val = ''.join(c for c in val if ord(c) >= 32 or c in '\t\n\r')
    
    return val


@dataclass(frozen=True)
class AppConfig:
    """Application configuration data model."""
    rpc_secret: str
    rpc_listen_all: bool = False
    rpc_port: int = 6800
    download_dir: str = ""
    log_level: str = "info"
    log_file: Optional[str] = None
    network_timeout: int = 30
    max_retries: int = 3
    cache_ttl: int = 3600
    overwrite_files: bool = False


class ConfigManager:
    """Centralized configuration management with environment variable support."""
    
    def __init__(self):
        self._config: Optional[AppConfig] = None
        self._warnings: List[str] = []
    
    def load_config(self) -> AppConfig:
        """Load configuration from environment variables with defaults."""
        if self._config is not None:
            return self._config
        
        self._warnings.clear()
        
        # RPC Configuration with validation
        rpc_listen_all = _env_bool("ARIA2_RPC_LISTEN_ALL", False)
        
        # RPC secret with length validation
        rpc_secret = _env_string("ARIA2_RPC_SECRET", "", max_length=256, 
                                allowed_chars="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_")
        if not rpc_secret:
            rpc_secret = self.generate_rpc_secret()
        elif len(rpc_secret) < 8:
            self._warnings.append(f"RPC secret is too short (minimum 8 characters), using auto-generated secret")
            rpc_secret = self.generate_rpc_secret()
        
        # RPC port with bounds checking
        rpc_port = _env_int("ARIA2_RPC_PORT", 6800, min_val=1024, max_val=65535)
        
        # Directory Configuration with path sanitization
        download_dir = _env_string("ARIA2_DOWNLOAD_DIR", "", max_length=500)
        # Basic path validation - no null bytes or control characters
        if download_dir and ('\0' in download_dir or any(ord(c) < 32 for c in download_dir if c not in '\t\n\r')):
            self._warnings.append("Invalid characters in download directory path, ignoring")
            download_dir = ""
        
        # Logging Configuration with validation
        log_level = _env_string("ARIA2_LOG_LEVEL", "info", max_length=10, 
                               allowed_chars="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ").lower()
        if log_level not in {"debug", "info", "warn", "error"}:
            self._warnings.append(f"Invalid log level '{log_level}', using 'info'")
            log_level = "info"
        
        # Log file with path sanitization
        log_file = _env_string("ARIA2_LOG_FILE", None, max_length=500)
        if log_file and ('\0' in log_file or any(ord(c) < 32 for c in log_file if c not in '\t\n\r')):
            self._warnings.append("Invalid characters in log file path, ignoring")
            log_file = None
        
        # Network Configuration with bounds checking
        network_timeout = _env_int("ARIA2_NETWORK_TIMEOUT", 30, min_val=1)
        max_retries = _env_int("ARIA2_MAX_RETRIES", 3, min_val=0)
        cache_ttl = _env_int("ARIA2_CACHE_TTL", 3600, min_val=1)
        
        # File Handling Configuration
        overwrite_files = _env_bool("ARIA2_OVERWRITE_FILES", False)
        
        # Validate port range
        if not (1024 <= rpc_port <= 65535):
            self._warnings.append(f"RPC port {rpc_port} outside recommended range (1024-65535)")
        
        # Check for port values outside recommended range in environment
        port_val = os.getenv("ARIA2_RPC_PORT")
        if port_val is not None:
            try:
                port_parsed = int(port_val.strip())
                if not (1024 <= port_parsed <= 65535):
                    self._warnings.append(f"RPC port {port_parsed} outside recommended range (1024-65535)")
            except (ValueError, AttributeError):
                pass
        
        # Check for invalid timeout values in environment
        timeout_val = os.getenv("ARIA2_NETWORK_TIMEOUT")
        if timeout_val is not None:
            try:
                timeout_parsed = int(timeout_val.strip())
                if timeout_parsed <= 0:
                    self._warnings.append(f"Invalid network timeout {timeout_parsed}")
            except (ValueError, AttributeError):
                pass
        
        # Check for invalid max retries in environment
        retries_val = os.getenv("ARIA2_MAX_RETRIES")
        if retries_val is not None:
            try:
                retries_parsed = int(retries_val.strip())
                if retries_parsed < 0:
                    self._warnings.append(f"Invalid max retries {retries_parsed}")
            except (ValueError, AttributeError):
                pass
        
        # Check for invalid cache TTL in environment
        cache_val = os.getenv("ARIA2_CACHE_TTL")
        if cache_val is not None:
            try:
                cache_parsed = int(cache_val.strip())
                if cache_parsed <= 0:
                    self._warnings.append(f"Invalid cache TTL {cache_parsed}")
            except (ValueError, AttributeError):
                pass
        
        # Security warnings
        if rpc_listen_all:
            self._warnings.append("RPC server configured for LAN access - ensure your network is secure")
        
        if len(rpc_secret) < 16:
            self._warnings.append("RPC secret is shorter than recommended (16+ characters)")
        
        # Validate RPC secret strength if provided by user
        user_secret = os.getenv("ARIA2_RPC_SECRET")
        if user_secret and len(user_secret) < 8:
            self._warnings.append("User-provided RPC secret is too short (minimum 8 characters recommended)")
        
        self._config = AppConfig(
            rpc_secret=rpc_secret,
            rpc_listen_all=rpc_listen_all,
            rpc_port=rpc_port,
            download_dir=download_dir,
            log_level=log_level,
            log_file=log_file,
            network_timeout=network_timeout,
            max_retries=max_retries,
            cache_ttl=cache_ttl,
            overwrite_files=overwrite_files
        )
        
        return self._config
    
    def get_aria2_args(self) -> List[str]:
        """Generate aria2c command line arguments from configuration."""
        config = self.load_config()
        args = [
            f"--rpc-listen-port={config.rpc_port}",
            f"--rpc-secret={config.rpc_secret}",
            "--enable-rpc=true",
        ]
        
        # Security: bind to localhost only by default for security
        if config.rpc_listen_all:
            args.append("--rpc-listen-all=true")
            # Log warning about security implications
            if hasattr(self, '_logger'):
                self._logger.warning("RPC server configured for LAN access - ensure network security")
        else:
            args.append("--rpc-listen-all=false")
        
        return args
    
    def generate_rpc_secret(self) -> str:
        """Generate a cryptographically secure random secret for RPC authentication."""
        return secrets.token_hex(16)
    
    def is_rpc_secure(self) -> bool:
        """Check if RPC configuration is secure (localhost-only with secret)."""
        config = self.load_config()
        return not config.rpc_listen_all and bool(config.rpc_secret)
    
    def validate_config(self) -> List[str]:
        """Validate configuration and return list of warnings."""
        # Trigger config loading which performs validation
        self.load_config()
        return self._warnings.copy()
    
    @property
    def config(self) -> AppConfig:
        """Get the current configuration."""
        return self.load_config()


# Backward compatibility functions
def load_config() -> AppConfig:
    """Load configuration (backward compatibility function)."""
    manager = ConfigManager()
    return manager.load_config()