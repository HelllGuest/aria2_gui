"""
Protocol definitions for type safety and interface contracts.

This module defines protocols (interfaces) for various components in the
Advanced Aria2 GUI application to improve type safety and code clarity.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Protocol, Union
import tkinter as tk
from tkinter import ttk


class LoggerProtocol(Protocol):
    """Protocol for logger objects."""
    
    def debug(self, message: str, **kwargs: Any) -> None:
        """Log debug message."""
        ...
    
    def info(self, message: str, **kwargs: Any) -> None:
        """Log info message."""
        ...
    
    def warning(self, message: str, **kwargs: Any) -> None:
        """Log warning message."""
        ...
    
    def error(self, message: str, **kwargs: Any) -> None:
        """Log error message."""
        ...
    
    def log_error(self, error: Exception, operation: str, context: Optional[Dict[str, Any]] = None) -> None:
        """Log error with full context."""
        ...


class ConfigManagerProtocol(Protocol):
    """Protocol for configuration manager objects."""
    
    def load_config(self) -> Any:
        """Load configuration from environment variables."""
        ...
    
    def get_aria2_args(self) -> List[str]:
        """Generate aria2c command line arguments."""
        ...
    
    def is_rpc_secure(self) -> bool:
        """Check if RPC configuration is secure."""
        ...
    
    def validate_config(self) -> List[str]:
        """Validate configuration and return warnings."""
        ...


class ErrorHandlerProtocol(Protocol):
    """Protocol for error handler objects."""
    
    def handle_error(
        self,
        error: Exception,
        operation: str,
        component: str,
        severity: Any = None,
        user_data: Optional[Dict[str, Any]] = None,
        retry_callback: Optional[Callable[[], Any]] = None
    ) -> Optional[Any]:
        """Handle an error with appropriate recovery strategies."""
        ...
    
    def handle_network_error(
        self,
        error: Exception,
        operation: str,
        url: Optional[str] = None,
        retry_callback: Optional[Callable[[], Any]] = None
    ) -> Optional[Any]:
        """Handle network-specific errors."""
        ...
    
    def handle_file_error(
        self,
        error: Exception,
        operation: str,
        file_path: Optional[str] = None,
        retry_callback: Optional[Callable[[], Any]] = None
    ) -> Optional[Any]:
        """Handle file I/O errors."""
        ...


class FileIOManagerProtocol(Protocol):
    """Protocol for file I/O manager objects."""
    
    def create_directory_safe(self, path: str, fallback_paths: Optional[List[str]] = None) -> str:
        """Create directory with fallback options."""
        ...
    
    def validate_file_path(self, path: str, operation: str) -> tuple[bool, str]:
        """Validate file path and return success status with error message."""
        ...
    
    def validate_directory_path(self, path: str, operation: str) -> tuple[bool, str]:
        """Validate directory path and return success status with error message."""
        ...
    
    def read_file_safe(self, path: str) -> tuple[Optional[bytes], Optional[str]]:
        """Read file with proper error handling."""
        ...
    
    def write_file_safe(self, path: str, content: Union[str, bytes], atomic: bool = True) -> tuple[bool, Optional[str]]:
        """Write file with proper error handling."""
        ...


class NetworkManagerProtocol(Protocol):
    """Protocol for network manager objects."""
    
    def get(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
        cache_ttl: float = 0,
        use_memory_cache: bool = True
    ) -> Any:
        """Perform GET request with retry logic and caching."""
        ...
    
    def download_file(
        self,
        url: str,
        file_path: Union[str, Any],
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
        progress_callback: Optional[Callable] = None,
        chunk_size: int = 8192
    ) -> bool:
        """Download file with retry logic and progress reporting."""
        ...
    
    def clear_cache(self, older_than: Optional[float] = None) -> int:
        """Clear cache files."""
        ...


class Aria2ManagerProtocol(Protocol):
    """Protocol for Aria2 manager objects."""
    
    def aria2_exists(self) -> bool:
        """Check if aria2 binary exists."""
        ...
    
    def download_and_extract_aria2(
        self,
        progress_callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> bool:
        """Download and extract aria2 binary."""
        ...
    
    def start_aria2(self, debug_options: Optional[List[str]] = None) -> Any:
        """Start aria2c process."""
        ...
    
    def stop_aria2(self) -> None:
        """Stop aria2c process."""
        ...
    
    def aria2_rpc(
        self,
        method: str,
        params: Optional[List[Any]] = None,
        cache_ttl: float = 0.0,
        max_retries: int = 3,
    ) -> Optional[Any]:
        """Make RPC call to aria2."""
        ...
    
    def test_rpc_connection(self) -> bool:
        """Test if RPC connection is working."""
        ...


class DownloadManagerProtocol(Protocol):
    """Protocol for download manager objects."""
    
    def start_polling(self) -> None:
        """Start polling for download status."""
        ...
    
    def stop_polling(self) -> None:
        """Stop polling for download status."""
        ...
    
    def start_download(
        self,
        torrent_file: Optional[str] = None,
        metalink_file: Optional[str] = None
    ) -> None:
        """Start a new download."""
        ...
    
    def pause_selected(self) -> None:
        """Pause selected downloads."""
        ...
    
    def resume_selected(self) -> None:
        """Resume selected downloads."""
        ...
    
    def remove_selected(self) -> None:
        """Remove selected downloads - FORCEFULLY stops and removes downloads."""
        ...
    
    def clear_selected(self) -> None:
        """Clear selected downloads - GENTLY removes downloads from the list."""
        ...
    
    def refresh_downloads(self) -> None:
        """Refresh download information."""
        ...


class GUIComponentsProtocol(Protocol):
    """Protocol for GUI components objects."""
    
    def create_menubar(self) -> None:
        """Create application menubar."""
        ...
    
    def build_basic_downloads_tab(self, parent: tk.Widget) -> None:
        """Build the basic downloads tab."""
        ...
    
    def build_advanced_auth_tab(self, parent: tk.Widget) -> None:
        """Build the advanced authentication tab."""
        ...


class AppProtocol(Protocol):
    """Protocol for the main application object."""
    
    # Core managers
    config_manager: ConfigManagerProtocol
    logging_manager: LoggerProtocol
    error_handler: ErrorHandlerProtocol
    file_io_manager: FileIOManagerProtocol
    aria2_manager: Aria2ManagerProtocol
    download_manager: DownloadManagerProtocol
    gui_components: GUIComponentsProtocol
    
    # GUI elements
    root: tk.Tk
    tree: Optional[ttk.Treeview]
    status_var: tk.StringVar
    
    # Variables
    url_var: tk.StringVar
    out_var: tk.StringVar
    dir_var: tk.StringVar
    cookie_file_var: tk.StringVar

    
    def get_default_download_dir(self) -> str:
        """Get default download directory."""
        ...
    
    def validate_download_directory(self, path: str) -> bool:
        """Validate download directory path."""
        ...
    
    def validate_cookie_file(self, path: str) -> bool:
        """Validate cookie file path."""
        ...

    def start_download(self) -> None:
        """Start a new download."""
        ...
    
    def clear_completed(self) -> None:
        """Clear completed downloads."""
        ...
    
    def open_download_folder(self) -> None:
        """Open the download folder."""
        ...
    
    def on_close(self) -> None:
        """Handle application shutdown."""
        ...


class SecurityManagerProtocol(Protocol):
    """Protocol for security manager objects."""
    
    def generate_rpc_secret(self) -> str:
        """Generate a cryptographically secure random secret."""
        ...
    
    def prepare_rpc_payload(self, method: str, params: Optional[List[Any]] = None) -> Dict[str, Any]:
        """Prepare RPC payload with security token authentication."""
        ...
    
    def validate_rpc_response(self, response: Any) -> bool:
        """Validate RPC response for security and correctness."""
        ...
    
    def is_rpc_secure(self) -> bool:
        """Check if current RPC configuration is secure."""
        ...
    
    def get_security_warnings(self) -> List[str]:
        """Get list of security warnings for current configuration."""
        ...


# Type aliases for commonly used types
ProgressCallback = Callable[[str], None]
ErrorCallback = Callable[[str], None]
UserNotificationCallback = Callable[[str, str], None]
ValidationResult = tuple[bool, str]
FileReadResult = tuple[Optional[bytes], Optional[str]]
FileWriteResult = tuple[bool, Optional[str]]