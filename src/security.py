"""
Security Manager Module - Handles RPC security including secret generation and token management.

This module provides secure RPC management for aria2c communication, including:
- Cryptographically secure secret generation
- RPC payload preparation with authentication tokens
- Security validation and configuration
"""

from __future__ import annotations

import secrets
from typing import Any, Dict, List, Optional
import requests
try:
    from .config import ConfigManager
except ImportError:
    from config import ConfigManager


class SecureRPCManager:
    """Handles RPC security including secret generation and token management."""
    
    def __init__(self, config: ConfigManager):
        """
        Initialize SecureRPCManager with configuration.
        
        Args:
            config: ConfigManager instance for accessing application configuration
        """
        self.config = config
        self._app_config = config.load_config()
        self.rpc_secret = self._app_config.rpc_secret
    
    def generate_rpc_secret(self) -> str:
        """
        Generate a cryptographically secure random secret for RPC authentication.
        
        Uses the secrets module to generate a 32-character hexadecimal string
        (16 bytes of entropy) suitable for RPC authentication.
        
        Returns:
            str: Cryptographically secure random secret (32 hex characters)
        """
        return secrets.token_hex(16)
    
    def prepare_rpc_payload(self, method: str, params: Optional[List[Any]] = None) -> Dict[str, Any]:
        """
        Prepare RPC payload with security token authentication.
        
        Constructs a JSON-RPC 2.0 payload with the RPC secret token as the first
        parameter for authentication. This ensures all RPC calls are authenticated.
        
        Args:
            method: RPC method name (e.g., "aria2.addUri")
            params: Optional list of method parameters
            
        Returns:
            Dict[str, Any]: Complete JSON-RPC payload with authentication token
            
        Example:
            >>> manager = SecureRPCManager(config)
            >>> payload = manager.prepare_rpc_payload("aria2.getVersion")
            >>> # Returns: {
            >>>     "jsonrpc": "2.0",
            >>>     "id": "qwer",
            >>>     "method": "aria2.getVersion",
            >>>     "params": ["token:abc123..."]
            >>> }
        """
        # Create base payload structure
        payload = {
            "jsonrpc": "2.0",
            "id": "qwer",
            "method": method
        }
        
        # Prepare authentication token
        token_param = f"token:{self.rpc_secret}"
        
        # Add parameters with token as first parameter
        if params:
            payload["params"] = [token_param] + list(params)
        else:
            payload["params"] = [token_param]
        
        return payload
    
    def validate_rpc_response(self, response: requests.Response) -> bool:
        """
        Validate RPC response for security and correctness.
        
        Checks the HTTP response status and JSON-RPC structure to ensure
        the response is valid and doesn't indicate security issues.
        
        Args:
            response: HTTP response from RPC call
            
        Returns:
            bool: True if response is valid and secure, False otherwise
        """
        try:
            # Check HTTP status
            if response.status_code != 200:
                return False
            
            # Parse JSON response
            json_data = response.json()
            
            # Validate JSON-RPC structure
            if not isinstance(json_data, dict):
                return False
            
            # Check for JSON-RPC version
            if json_data.get("jsonrpc") != "2.0":
                return False
            
            # Must have either result or error, but not both
            has_result = "result" in json_data
            has_error = "error" in json_data
            
            if not (has_result or has_error) or (has_result and has_error):
                return False
            
            # Check for authentication errors
            if has_error:
                error = json_data["error"]
                if isinstance(error, dict):
                    error_code = error.get("code")
                    # Check for authentication-related error codes
                    if error_code in [-32600, -32601, -32602]:  # Invalid request/method/params
                        # Could indicate authentication failure
                        return False
            
            return True
            
        except (ValueError, KeyError, TypeError):
            # JSON parsing or structure validation failed
            return False
    
    def is_rpc_secure(self) -> bool:
        """
        Check if current RPC configuration is secure.
        
        Validates that RPC is configured with proper security settings:
        - RPC secret is present and sufficiently strong
        - RPC is bound to localhost only (unless explicitly configured for LAN)
        
        Returns:
            bool: True if RPC configuration is secure
        """
        # Check if secret exists and is strong enough
        if not self.rpc_secret or len(self.rpc_secret) < 16:
            return False
        
        # Check if RPC is bound to localhost only (secure by default)
        if self._app_config.rpc_listen_all:
            # LAN access is enabled - less secure but may be intentional
            # Still considered "secure" if user explicitly configured it
            return True
        
        return True
    
    def get_security_warnings(self) -> List[str]:
        """
        Get list of security warnings for current configuration.
        
        Analyzes the current RPC security configuration and returns
        a list of warnings about potential security issues.
        
        Returns:
            List[str]: List of security warning messages
        """
        warnings = []
        
        # Check RPC secret strength
        if not self.rpc_secret:
            warnings.append("No RPC secret configured - RPC access is unprotected")
        elif len(self.rpc_secret) < 16:
            warnings.append("RPC secret is shorter than recommended (16+ characters)")
        elif len(self.rpc_secret) < 8:
            warnings.append("RPC secret is too short (minimum 8 characters)")
        
        # Check network binding
        if self._app_config.rpc_listen_all:
            warnings.append("RPC server is accessible from LAN - ensure network security")
        
        # Check port configuration
        if self._app_config.rpc_port < 1024:
            warnings.append("RPC port is in privileged range (< 1024)")
        elif self._app_config.rpc_port > 65535:
            warnings.append("RPC port is outside valid range (> 65535)")
        
        return warnings
    
    def regenerate_secret(self) -> str:
        """
        Generate a new RPC secret and update configuration.
        
        Creates a new cryptographically secure secret and updates
        the internal configuration. Note: This does not persist
        the new secret - it only affects the current session.
        
        Returns:
            str: New RPC secret
        """
        new_secret = self.generate_rpc_secret()
        self.rpc_secret = new_secret
        return new_secret
    
    @property
    def current_secret(self) -> str:
        """
        Get the current RPC secret.
        
        Returns:
            str: Current RPC secret
        """
        return self.rpc_secret
    
    @property
    def is_lan_access_enabled(self) -> bool:
        """
        Check if LAN access is enabled for RPC.
        
        Returns:
            bool: True if RPC is accessible from LAN
        """
        return self._app_config.rpc_listen_all