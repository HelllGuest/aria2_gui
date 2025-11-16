"""
Aria2 Manager Module - Handles aria2c binary setup, execution and RPC communication.

Version: 1.0
Author: Anoop Kumar
License: MIT
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import socket
import subprocess
import tarfile
import tempfile
import time
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import psutil
import requests
try:
    from .config import ConfigManager
    from .security import SecureRPCManager
    from .network_manager import NetworkManager
    from .error_handler import ErrorHandler, ErrorSeverity
    from .constants import (
        MAX_RETRIES, RETRY_DELAY, RPC_TIMEOUT, 
        DEFAULT_ARIA2_VERSION, DEFAULT_ARIA2_TAG,
        MAX_RPC_CALLS_PER_MINUTE, PROCESS_CACHE_TTL
    )
except ImportError:
    from config import ConfigManager
    from security import SecureRPCManager
    from network_manager import NetworkManager
    from error_handler import ErrorHandler, ErrorSeverity
    from constants import (
        MAX_RETRIES, RETRY_DELAY, RPC_TIMEOUT, 
        DEFAULT_ARIA2_VERSION, DEFAULT_ARIA2_TAG,
        MAX_RPC_CALLS_PER_MINUTE, PROCESS_CACHE_TTL
    )

# Cache for platform configuration to avoid repeated network calls
# Session for connection pooling
session = requests.Session()
_platform_config_cache: Dict[str, Any] = {}


@lru_cache(maxsize=1)
def get_latest_aria2_version(network_manager: Optional[NetworkManager] = None) -> Tuple[str, str]:
    """
    Fetch the latest aria2 version from GitHub releases.

    Args:
        network_manager: Optional NetworkManager for resilient requests

    Returns:
        Tuple[str, str]: Version number and tag name
    """
    try:
        # GitHub API endpoint for aria2 releases
        api_url = "https://api.github.com/repos/aria2/aria2/releases/latest"
        
        if network_manager:
            # Use NetworkManager with caching (cache for 1 hour)
            response = network_manager.get(api_url, cache_ttl=3600)
        else:
            # Fallback to direct request
            response = session.get(api_url, timeout=10)
            response.raise_for_status()

        release_data = response.json()
        version = release_data["tag_name"]

        # Extract version number (e.g., "release-1.37.0" -> "1.37.0")
        version_match = re.search(r"release-(\d+\.\d+\.\d+)", version)
        if version_match:
            return version_match.group(1), version
        else:
            # Fallback to hardcoded version if parsing fails
            return DEFAULT_ARIA2_VERSION, DEFAULT_ARIA2_TAG
    except Exception as e:
        print(f"Failed to fetch latest aria2 version: {e}")
        # Fallback to hardcoded version
        return DEFAULT_ARIA2_VERSION, DEFAULT_ARIA2_TAG


def get_platform_config(network_manager: Optional[NetworkManager] = None) -> Dict[str, Any]:
    """
    Get platform-specific configuration with latest version.

    Args:
        network_manager: Optional NetworkManager for resilient requests

    Returns:
        Dict[str, Any]: Configuration dictionary with platform-specific settings
    """
    os_name = platform.system()

    # Return cached config if available
    if os_name in _platform_config_cache:
        return _platform_config_cache[os_name]

    # Get latest version
    version_num, version_tag = get_latest_aria2_version(network_manager)

    configs = {
        "Windows": {"executable": "aria2c.exe", "archive_type": "zip"},
        "Darwin": {"executable": "aria2c", "archive_type": "tar.bz2"},
        "Linux": {"executable": "aria2c", "archive_type": "tar.bz2"},
    }

    config = configs.get(os_name, configs["Linux"])
    config["version"] = version_num

    # Build download URL based on platform and latest version
    if os_name == "Windows":
        config["download_url"] = (
            f"https://github.com/aria2/aria2/releases/download/{version_tag}/"
            f"aria2-{version_num}-win-64bit-build1.zip"
        )
    elif os_name == "Darwin":
        config["download_url"] = (
            f"https://github.com/aria2/aria2/releases/download/{version_tag}/"
            f"aria2-{version_num}-osx-darwin.tar.bz2"
        )
    else:  # Linux
        config["download_url"] = (
            f"https://github.com/aria2/aria2/releases/download/{version_tag}/"
            f"aria2-{version_num}.tar.bz2"
        )

    # Cache the config
    _platform_config_cache[os_name] = config

    return config


# Cache for process information to avoid repeated scanning
import threading
_process_cache = {}
_last_process_scan_time = 0
_process_cache_lock = threading.Lock()  # Thread safety for process cache


def kill_existing_aria2() -> None:
    """
    Kill any existing aria2c processes with caching and race condition handling.
    
    This function implements a thread-safe caching mechanism to avoid repeated 
    process scanning within a short time window. The cache has a TTL (time-to-live) 
    of 5 seconds to balance performance with accuracy.
    
    Thread Safety:
    - Uses threading.Lock to ensure thread-safe access to global cache variables
    - Prevents race conditions when multiple threads call this function
    - Cache operations are atomic within the lock context
    
    Cache Behavior:
    - Process list is cached for 5 seconds to avoid expensive psutil scans
    - Cache is cleared after killing processes to ensure fresh scan on next call
    - Race conditions are handled by catching NoSuchProcess exceptions
    
    Performance Considerations:
    - psutil.process_iter() can be expensive on systems with many processes
    - Caching reduces overhead but may miss rapidly spawning processes
    - Process name matching uses case-insensitive substring search
    """
    global _process_cache, _last_process_scan_time

    try:
        with _process_cache_lock:  # Thread-safe cache access
            current_time = time.time()
            aria2c_processes = []

            # Use cached process info if available and recent
            # Cache TTL prevents expensive process scanning on rapid successive calls
            if (
                _process_cache
                and current_time - _last_process_scan_time < PROCESS_CACHE_TTL
            ):
                aria2c_processes = _process_cache.get("aria2c", [])
            else:
                # Scan for processes only once and cache the results
                # This is the most expensive operation in this function
                for proc in psutil.process_iter(["pid", "name"]):
                    try:
                        # Case-insensitive substring match for aria2c processes
                        if proc.info["name"] and "aria2c" in proc.info["name"].lower():
                            aria2c_processes.append(proc)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        # NoSuchProcess: Process terminated between iteration and info access
                        # AccessDenied: Process belongs to another user or is protected
                        continue

                # Update cache with current scan results
                _process_cache["aria2c"] = aria2c_processes
                _last_process_scan_time = current_time

        # Kill all discovered processes (outside lock to avoid holding it too long)
        if aria2c_processes:
            killed_count = 0
            for proc in aria2c_processes:
                try:
                    print(f"Killing existing aria2c process: {proc.info['pid']}")
                    proc.kill()  # SIGKILL on Unix, TerminateProcess on Windows
                    killed_count += 1
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    # Process may have terminated naturally or access denied
                    continue

            # Brief sleep to allow processes to terminate gracefully
            # This prevents immediate restart conflicts and resource cleanup issues
            if killed_count > 0:
                time.sleep(0.1)  # 100ms should be sufficient for process cleanup

            # Clear the cache after killing processes to ensure fresh scan on next call
            # This prevents stale process references and ensures accuracy
            with _process_cache_lock:
                _process_cache = {}
            
    except Exception as e:
        # Catch-all for unexpected errors (e.g., system-level issues)
        print(f"Error killing existing aria2c processes: {e}")
        # Clear cache on error to prevent stale data
        with _process_cache_lock:
            _process_cache = {}


def cleanup_locked_files(bin_dir: Path, logger: Optional[Any] = None) -> int:
    """
    Clean up any locked files in the bin directory with enhanced error handling.
    
    This function attempts to remove files that may be locked by terminated processes
    or incomplete downloads. It implements specific error handling for different
    types of file system errors.

    Args:
        bin_dir: Directory to clean up
        logger: Optional logger for structured logging

    Returns:
        int: Number of files successfully cleaned up
        
    Error Handling:
    - PermissionError: File is locked by another process or insufficient permissions
    - FileNotFoundError: File was removed by another process during cleanup
    - OSError: General file system errors (disk full, network issues, etc.)
    - Exception: Catch-all for unexpected errors
    
    Fallback Mechanisms:
    - Continues cleanup even if individual files fail
    - Logs specific error types for troubleshooting
    - Returns count of successful cleanups for monitoring
    """
    cleaned_count = 0
    failed_files = []
    
    try:
        if not bin_dir.exists():
            if logger:
                logger.debug("Cleanup directory does not exist", path=str(bin_dir))
            return 0
            
        for file_path in bin_dir.glob("*"):
            if file_path.is_file():
                try:
                    # Try to remove the file
                    file_path.unlink()
                    cleaned_count += 1
                    if logger:
                        logger.debug("File cleaned up successfully", path=str(file_path))
                    else:
                        print(f"Cleaned up: {file_path}")
                        
                except PermissionError as e:
                    # File is locked by another process or insufficient permissions
                    failed_files.append((str(file_path), "permission_denied"))
                    if logger:
                        logger.warning("Permission denied during cleanup", 
                                     path=str(file_path), error=str(e))
                    else:
                        print(f"Permission denied: {file_path} - {e}")
                        
                except FileNotFoundError:
                    # File was removed by another process - not an error
                    if logger:
                        logger.debug("File already removed during cleanup", path=str(file_path))
                    
                except OSError as e:
                    # General file system errors
                    failed_files.append((str(file_path), "os_error"))
                    if logger:
                        logger.warning("OS error during cleanup", 
                                     path=str(file_path), error=str(e))
                    else:
                        print(f"OS error removing {file_path}: {e}")
                        
                except Exception as e:
                    # Unexpected errors
                    failed_files.append((str(file_path), "unexpected_error"))
                    if logger:
                        logger.error("Unexpected error during cleanup", 
                                   path=str(file_path), error=str(e))
                    else:
                        print(f"Unexpected error removing {file_path}: {e}")
                        
    except Exception as e:
        # Directory-level errors
        if logger:
            logger.error("Error during directory cleanup", 
                       directory=str(bin_dir), error=str(e))
        else:
            print(f"Error during cleanup of {bin_dir}: {e}")
    
    # Log summary if there were failures
    if failed_files and logger:
        logger.info("Cleanup completed with some failures", 
                   cleaned=cleaned_count, failed=len(failed_files),
                   directory=str(bin_dir))
    elif logger:
        logger.info("Cleanup completed successfully", 
                   cleaned=cleaned_count, directory=str(bin_dir))
    
    return cleaned_count


def find_available_port(start_port: int = 6800, max_attempts: int = 10) -> int:
    """
    Find an available port starting from start_port.

    Args:
        start_port: Starting port number to check
        max_attempts: Maximum number of ports to try

    Returns:
        int: Available port number

    Raises:
        RuntimeError: If no available port is found
    """
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("localhost", port))
                return port
        except OSError:
            continue
    raise RuntimeError(
        f"No available port found in range {start_port}-{start_port + max_attempts - 1}"
    )


class Aria2Manager:
    """Manages aria2c binary setup, execution and RPC communication."""

    def __init__(self, base_dir: Optional[Union[str, Path]] = None, error_handler: Optional[ErrorHandler] = None, logger: Optional[Any] = None):
        """
        Initialize Aria2Manager.

        Args:
            base_dir: Base directory for aria2 binary
            error_handler: Optional error handler for centralized error management
            logger: Optional logger for NetworkManager
        """
        self.base_dir: Path = (
            Path(base_dir) if base_dir else Path(__file__).parent.parent
        )
        self.bin_dir: Path = self.base_dir / "bin"
        self.aria2_path: Optional[Path] = None
        self.aria2_proc: Optional[subprocess.Popen] = None
        self.error_handler = error_handler
        self._should_be_running: bool = False  # Track if aria2 should be running
        
        # Rate limiting for RPC calls
        self._rpc_call_times = []
        self._rpc_lock = threading.Lock()
        
        # Initialize configuration and security managers
        self._config_manager = ConfigManager()
        self._app_config = self._config_manager.load_config()
        self._security_manager = SecureRPCManager(self._config_manager)
        
        # Initialize network manager if logger is available
        if logger:
            self.network_manager = NetworkManager(logger)
        else:
            self.network_manager = None
        
        # Use configured RPC port or find available one
        self.rpc_port: int = self._app_config.rpc_port
        if self.rpc_port == 6800:  # Default port, check if available
            try:
                self.rpc_port = find_available_port(self.rpc_port)
            except RuntimeError as e:
                if self.error_handler:
                    self.error_handler.handle_error(
                        e, "find available RPC port", "aria2_manager", ErrorSeverity.MEDIUM
                    )
                # Fallback to any available port
                self.rpc_port = find_available_port(6801)
        
        self.rpc_url: str = f"http://localhost:{self.rpc_port}/jsonrpc"
        
        # Use security manager for RPC secret
        self._rpc_secret: str = self._security_manager.current_secret

        self._setup_aria2_path()

    def _setup_aria2_path(self) -> None:
        """Setup aria2 binary path using platform-specific configuration."""
        os_name = platform.system()
        configs = {
            "Windows": {"executable": "aria2c.exe"},
            "Darwin": {"executable": "aria2c"},
            "Linux": {"executable": "aria2c"},
        }
        config = configs.get(os_name, configs["Linux"])
        self.aria2_path = self.bin_dir / config["executable"]

    def ensure_bin_dir(self) -> None:
        """Ensure bin directory exists."""
        self.bin_dir.mkdir(exist_ok=True, parents=True)

    def aria2_exists(self) -> bool:
        """
        Check if aria2 binary exists.

        Returns:
            bool: True if aria2 binary exists
        """
        return self.aria2_path is not None and self.aria2_path.exists()

    def download_and_extract_aria2(
        self,
        progress_callback: Optional[Callable[[str], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
    ) -> bool:
        """
        Download and extract aria2 binary.

        Args:
            progress_callback: Callback for progress updates
            error_callback: Callback for error messages

        Returns:
            bool: True if successful
        """
        # Get platform configuration
        try:
            config = get_platform_config(self.network_manager)
            url = config["download_url"]
            archive_type = config["archive_type"]
            executable = config["executable"]

            # Ensure bin directory exists
            self.ensure_bin_dir()

            # Kill any existing aria2c processes first
            kill_existing_aria2()

            # Clean up any locked files
            cleanup_locked_files(self.bin_dir)

            # Create a unique temporary file
            temp_file_handle, temp_file_path = tempfile.mkstemp(
                prefix="aria2_download_", suffix=f".{archive_type}", dir=self.bin_dir
            )
            os.close(temp_file_handle)
            temp_file = Path(temp_file_path)

            # Download with progress updates
            if progress_callback:
                progress_callback(
                    f"Downloading aria2 {config.get('version', 'latest')}..."
                )

            # Download with NetworkManager if available, otherwise fallback
            if self.network_manager:
                # Use NetworkManager for resilient download
                def download_progress(progress, downloaded, total):
                    if progress_callback:
                        progress_callback(f"Downloading aria2... {progress:.1f}%")
                
                success = self.network_manager.download_file(
                    url, temp_file, progress_callback=download_progress
                )
                if not success:
                    if error_callback:
                        error_callback("Failed to download aria2 using NetworkManager")
                    return False
            else:
                # Fallback to direct download with retry
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        with requests.get(url, stream=True, timeout=30) as response:
                            response.raise_for_status()
                            with open(temp_file, "wb") as f:
                                for chunk in response.iter_content(chunk_size=8192):
                                    f.write(chunk)
                        break
                    except requests.RequestException as e:
                        if attempt < max_retries - 1:
                            if progress_callback:
                                progress_callback(
                                    f"Download attempt {attempt+1} failed, retrying..."
                                )
                            time.sleep(2)
                        else:
                            if error_callback:
                                error_callback(
                                    "Failed to download aria2 after "
                                    f"{max_retries} attempts: {e}"
                                )
                            return False

            # Extract
            if progress_callback:
                progress_callback("Extracting aria2...")

            # Create a temporary directory for extraction
            with tempfile.TemporaryDirectory(dir=self.bin_dir) as extract_dir:
                extraction_success = False
                try:
                    if archive_type == "zip":
                        with zipfile.ZipFile(temp_file, "r") as zip_ref:
                            # Validate archive contents before extraction
                            executable_found = any(
                                name.endswith(executable) for name in zip_ref.namelist()
                            )
                            if not executable_found:
                                if error_callback:
                                    error_callback(
                                        f"Executable {executable} not found in archive"
                                    )
                                return False

                            # Extract to temporary directory with enhanced safety checks
                            for member in zip_ref.infolist():
                                # Security check: prevent path traversal attacks
                                if (os.path.isabs(member.filename) or 
                                    ".." in member.filename or 
                                    member.filename.startswith("/") or
                                    "\\" in member.filename.replace("\\", "/") and ".." in member.filename.replace("\\", "/")):
                                    continue
                                
                                # Additional security: normalize path and check again
                                normalized_path = os.path.normpath(member.filename)
                                if normalized_path.startswith("..") or os.path.isabs(normalized_path):
                                    continue
                                    
                                # Extract safely
                                zip_ref.extract(member, extract_dir)

                            # Find the executable
                            for root, _, files in os.walk(extract_dir):
                                for file in files:
                                    if file == executable:
                                        source_path = os.path.join(root, file)
                                        # Copy to final location
                                        if self.aria2_path is not None:
                                            shutil.copy2(source_path, self.aria2_path)
                                        extraction_success = True
                                        break
                                if extraction_success:
                                    break
                    else:  # tar.bz2, tar.gz, etc.
                        with tarfile.open(temp_file, "r:*") as tar_ref:
                            # Validate archive contents
                            executable_found = any(
                                os.path.basename(member.name) == executable
                                for member in tar_ref.getmembers()
                            )
                            if not executable_found:
                                if error_callback:
                                    error_callback(
                                        f"Executable {executable} not found in archive"
                                    )
                                return False

                            # Extract to temporary directory with enhanced safety checks
                            def safe_extract(tar, path):
                                """Safely extract tar members, preventing path traversal."""
                                for member in tar.getmembers():
                                    # Security check: prevent path traversal attacks
                                    if (os.path.isabs(member.name) or 
                                        ".." in member.name or 
                                        member.name.startswith("/") or
                                        member.name.startswith("\\")):
                                        continue
                                    
                                    # Additional security: normalize path and check again
                                    normalized_path = os.path.normpath(member.name)
                                    if normalized_path.startswith("..") or os.path.isabs(normalized_path):
                                        continue
                                    
                                    # Ensure member is a regular file (not symlink, device, etc.)
                                    if not member.isfile():
                                        continue
                                        
                                    # Extract safely
                                    tar.extract(member, path)
                            
                            safe_extract(tar_ref, extract_dir)

                            # Find the executable
                            for root, _, files in os.walk(extract_dir):
                                for file in files:
                                    if file == executable:
                                        source_path = os.path.join(root, file)
                                        # Copy to final location
                                        if self.aria2_path is not None:
                                            shutil.copy2(source_path, self.aria2_path)
                                        extraction_success = True
                                        break
                                if extraction_success:
                                    break
                finally:
                    # Always attempt to remove the temp file
                    try:
                        temp_file.unlink()
                    except Exception as e:
                        print(f"Warning: Could not remove temp file {temp_file}: {e}")

            if not extraction_success:
                if error_callback:
                    error_callback("Failed to extract aria2 executable from archive.")
                return False

            # Set permissions on Unix
            if platform.system() != "Windows":
                os.chmod(str(self.aria2_path), 0o755)

            # Verify the executable works
            try:
                result = subprocess.run(
                    [str(self.aria2_path), "--version"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if result.returncode != 0:
                    if error_callback:
                        error_callback(f"aria2c verification failed: {result.stderr}")
                    return False
            except Exception as e:
                if error_callback:
                    error_callback(f"aria2c verification failed: {e}")
                return False

            if progress_callback:
                progress_callback("aria2 setup complete.")
            return True

        except Exception as e:
            if error_callback:
                error_callback(f"Failed to download/extract aria2: {e}")
            return False

    def get_process_status(self) -> Dict[str, Any]:
        """
        Get comprehensive process status information.
        
        Returns:
            Dict[str, Any]: Process status information including:
                - process_running: bool - Whether aria2c process is running
                - process_pid: Optional[int] - Process ID if running
                - rpc_connected: bool - Whether RPC connection is working
                - rpc_url: str - RPC endpoint URL
                - uptime: Optional[float] - Process uptime in seconds
                - memory_usage: Optional[int] - Memory usage in bytes
                - cpu_percent: Optional[float] - CPU usage percentage
        """
        status = {
            "process_running": False,
            "process_pid": None,
            "rpc_connected": False,
            "rpc_url": self.rpc_url,
            "uptime": None,
            "memory_usage": None,
            "cpu_percent": None,
            "error": None
        }
        
        try:
            # Check if our managed process is running
            if self.aria2_proc and self.aria2_proc.poll() is None:
                status["process_running"] = True
                status["process_pid"] = self.aria2_proc.pid
                
                # Get process information using psutil
                try:
                    proc = psutil.Process(self.aria2_proc.pid)
                    status["uptime"] = time.time() - proc.create_time()
                    status["memory_usage"] = proc.memory_info().rss
                    status["cpu_percent"] = proc.cpu_percent()
                except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
                    status["error"] = f"Process info unavailable: {e}"
            
            # Test RPC connection
            status["rpc_connected"] = self.test_rpc_connection()
            
        except Exception as e:
            status["error"] = f"Status check failed: {e}"
        
        return status
    
    def monitor_process_health(self) -> bool:
        """
        Monitor process health and attempt recovery if needed.
        
        Returns:
            bool: True if process is healthy or recovery successful, False otherwise
        """
        try:
            status = self.get_process_status()
            
            # Log process status
            if hasattr(self, 'error_handler') and self.error_handler:
                logger = getattr(self.error_handler, 'logger', None)
                if logger:
                    logger.debug("Process health check", **status)
            
            # If process is not running but should be, attempt restart
            if not status["process_running"] and hasattr(self, '_should_be_running'):
                if getattr(self, '_should_be_running', False):
                    try:
                        self.start_aria2()
                        return True
                    except Exception as e:
                        if self.error_handler:
                            self.error_handler.handle_process_error(
                                e, "automatic process restart", "aria2c"
                            )
                        return False
            
            # If process is running but RPC is not connected, there might be an issue
            if status["process_running"] and not status["rpc_connected"]:
                # Give it a moment for RPC to become available
                time.sleep(1)
                if not self.test_rpc_connection():
                    if self.error_handler:
                        self.error_handler.handle_error(
                            RuntimeError("RPC connection lost"),
                            "RPC health check", "aria2_manager", ErrorSeverity.HIGH
                        )
                    return False
            
            return status["process_running"] and status["rpc_connected"]
            
        except Exception as e:
            if self.error_handler:
                self.error_handler.handle_error(
                    e, "process health monitoring", "aria2_manager", ErrorSeverity.MEDIUM
                )
            return False

    def start_aria2(
        self, debug_options: Optional[List[str]] = None
    ) -> subprocess.Popen:
        """
        Start aria2c process.

        Args:
            debug_options: Additional command line options for debugging

        Returns:
            subprocess.Popen: Process object

        Raises:
            FileNotFoundError: If aria2c binary is not found
            RuntimeError: If aria2c fails to start
        """
        # Check if we already have a running process
        if self.aria2_proc is not None and self.aria2_proc.poll() is None:
            return self.aria2_proc

        if not self.aria2_path or not self.aria2_path.exists():
            raise FileNotFoundError(f"aria2c not found at: {self.aria2_path}")

        # Kill any existing aria2c processes first
        kill_existing_aria2()

        # Use secure configuration from ConfigManager
        config_args = self._config_manager.get_aria2_args()
        
        # Build complete argument list with secure defaults
        args = [str(self.aria2_path)] + config_args + [
            '--rpc-allow-origin-all',
            '--quiet=true'
        ]

        if debug_options:
            args.extend(debug_options)

        try:
            # Log the command being executed for debugging
            if self.error_handler and hasattr(self.error_handler, 'logger'):
                self.error_handler.logger.info(f"Starting aria2c with command: {' '.join(args)}")
                self.error_handler.logger.info(f"RPC URL will be: {self.rpc_url}")
            
            if debug_options and any("--log" in opt for opt in debug_options):
                # Use PIPE for stdout/stderr to capture output
                self.aria2_proc = subprocess.Popen(
                    args,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    # Use lower priority for better UI responsiveness
                    creationflags=(
                        subprocess.BELOW_NORMAL_PRIORITY_CLASS
                        if platform.system() == "Windows"
                        else 0
                    ),
                )
            else:
                self.aria2_proc = subprocess.Popen(
                    args,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    # Use lower priority for better UI responsiveness
                    creationflags=(
                        subprocess.BELOW_NORMAL_PRIORITY_CLASS
                        if platform.system() == "Windows"
                        else 0
                    ),
                )

            # Use a more efficient polling strategy with exponential backoff
            start_time = time.time()
            retry_interval = 0.1  # Start with 100ms
            max_interval = 1.0  # Max 1 second
            timeout = 15  # Increased timeout (15 seconds)

            # Check if process started successfully
            if self.aria2_proc.poll() is not None:
                # Process has already terminated
                raise RuntimeError(f"aria2c process terminated immediately with exit code: {self.aria2_proc.returncode}")

            while time.time() - start_time < timeout:
                # Check if process is still running
                if self.aria2_proc.poll() is not None:
                    raise RuntimeError(f"aria2c process died during startup with exit code: {self.aria2_proc.returncode}")
                
                if self.test_rpc_connection():
                    self._should_be_running = True  # Mark as should be running
                    return self.aria2_proc

                # Sleep with exponential backoff
                time.sleep(retry_interval)
                retry_interval = min(retry_interval * 1.5, max_interval)

            # If we get here, RPC server didn't start in time
            elapsed = time.time() - start_time
            process_status = "running" if self.aria2_proc.poll() is None else f"terminated with code {self.aria2_proc.returncode}"
            raise RuntimeError(f"aria2c RPC server failed to start within {timeout}s (elapsed: {elapsed:.1f}s, process: {process_status})")
        except Exception as e:
            raise RuntimeError(f"Failed to start aria2c: {e}")

    def stop_aria2(self) -> None:
        """Stop aria2c process with faster shutdown."""
        self._should_be_running = False  # Mark as should not be running
        if self.aria2_proc and self.aria2_proc.poll() is None:
            try:
                # Try to shutdown gracefully first (with shorter timeout)
                self.aria2_rpc("aria2.shutdown")

                # Wait for process to terminate (reduced from 5s to 1s)
                for _ in range(2):  # Wait up to 1 second
                    if self.aria2_proc.poll() is not None:
                        break
                    time.sleep(0.5)

                # Force terminate if still running (reduced timeout)
                if self.aria2_proc.poll() is None:
                    self.aria2_proc.terminate()
                    try:
                        self.aria2_proc.wait(timeout=1)  # Reduced from 5s to 1s
                    except subprocess.TimeoutExpired:
                        self.aria2_proc.kill()
            except Exception as e:
                print(f"Error stopping aria2c: {e}")
                # Make sure process is killed immediately
                if self.aria2_proc.poll() is None:
                    self.aria2_proc.kill()

        # Also kill any other aria2c processes
        kill_existing_aria2()

    # Cache for RPC results
    _rpc_cache = {}
    _rpc_cache_ttl = {}  # Time-to-live for cached results

    def aria2_rpc(
        self,
        method: str,
        params: Optional[List[Any]] = None,
        cache_ttl: float = 0.0,  # Time to live for cache in seconds, 0 = no cache
        max_retries: int = MAX_RETRIES,
    ) -> Optional[Any]:
        """
        Make RPC call to aria2 with secure authentication and rate limiting.

        Args:
            method: RPC method name
            params: RPC parameters
            cache_ttl: Time to live for cache in seconds, 0 = no cache
            max_retries: Maximum number of retry attempts

        Returns:
            Optional[Any]: RPC result or None if failed
        """
        # Rate limiting check
        with self._rpc_lock:
            current_time = time.time()
            
            # Clean up old call times (older than 1 minute)
            self._rpc_call_times = [t for t in self._rpc_call_times if current_time - t < 60]
            
            # Check if we've exceeded the rate limit
            if len(self._rpc_call_times) >= MAX_RPC_CALLS_PER_MINUTE:
                if self.error_handler:
                    self.error_handler.handle_error(
                        RuntimeError("RPC rate limit exceeded"),
                        f"RPC call to {method}",
                        "aria2_manager",
                        ErrorSeverity.MEDIUM
                    )
                print(f"RPC rate limit exceeded for method: {method}")
                return None
            
            # Record this call
            self._rpc_call_times.append(current_time)

        # Generate cache key
        cache_key = f"{method}_{str(params)}"

        # Check cache first
        if cache_ttl > 0 and cache_key in self._rpc_cache:
            if current_time - self._rpc_cache_ttl.get(cache_key, 0) < cache_ttl:
                return self._rpc_cache[cache_key]

        # Use security manager to prepare authenticated payload
        payload = self._security_manager.prepare_rpc_payload(method, params)

        # Retry logic for better reliability
        for attempt in range(max_retries):
            try:
                # Use a shorter timeout for better responsiveness
                r = session.post(self.rpc_url, json=payload, timeout=RPC_TIMEOUT)
                r.raise_for_status()
                
                # Validate response using security manager
                if not self._security_manager.validate_rpc_response(r):
                    print(f"RPC response validation failed for method: {method}")
                    if attempt < max_retries - 1:
                        time.sleep(RETRY_DELAY * (attempt + 1))
                        continue
                    return None
                
                result = r.json().get("result")

                # Cache the result if TTL is specified
                if cache_ttl > 0:
                    self._rpc_cache[cache_key] = result
                    self._rpc_cache_ttl[cache_key] = current_time

                    # Clean up old cache entries periodically
                    if len(self._rpc_cache) > 50 and len(self._rpc_cache) % 25 == 0:
                        self._clean_rpc_cache(current_time)

                return result
            except requests.RequestException as e:
                if self.error_handler:
                    if attempt < max_retries - 1:
                        # Let error handler manage the retry
                        self.error_handler.handle_rpc_error(
                            e, f"RPC call to {method}", method
                        )
                        time.sleep(RETRY_DELAY * (attempt + 1))  # Exponential backoff
                    else:
                        # Final attempt failed
                        self.error_handler.handle_rpc_error(
                            e, f"RPC call to {method} (final attempt)", method
                        )
                else:
                    if attempt < max_retries - 1:
                        print(
                            f"RPC request failed (attempt {attempt + 1}/{max_retries}): {e}"
                        )
                        time.sleep(RETRY_DELAY * (attempt + 1))  # Exponential backoff
                    else:
                        print(f"RPC request failed after {max_retries} attempts: {e}")
            except Exception as e:
                if self.error_handler:
                    if attempt < max_retries - 1:
                        self.error_handler.handle_error(
                            e, f"Unexpected error in RPC call to {method}", "aria2_manager", ErrorSeverity.MEDIUM
                        )
                        time.sleep(RETRY_DELAY * (attempt + 1))  # Exponential backoff
                    else:
                        self.error_handler.handle_error(
                            e, f"Unexpected error in RPC call to {method} (final attempt)", "aria2_manager", ErrorSeverity.HIGH
                        )
                else:
                    if attempt < max_retries - 1:
                        print(
                            "Unexpected error in aria2_rpc "
                            f"(attempt {attempt + 1}/{max_retries}): {e}"
                        )
                        time.sleep(RETRY_DELAY * (attempt + 1))  # Exponential backoff
                    else:
                        print(
                            "Unexpected error in aria2_rpc after "
                            f"{max_retries} attempts: {e}"
                        )

        return None

    def _clean_rpc_cache(self, current_time: float) -> None:
        """Clean up expired RPC cache entries."""
        try:
            expired_keys = []
            for key, cache_time in self._rpc_cache_ttl.items():
                # Remove entries older than 1 hour
                if current_time - cache_time > 3600:
                    expired_keys.append(key)
            
            for key in expired_keys:
                self._rpc_cache.pop(key, None)
                self._rpc_cache_ttl.pop(key, None)
                
        except Exception as e:
            print(f"Error cleaning RPC cache: {e}")

    def _clean_rpc_cache(self, current_time: float) -> None:
        """Clean up expired cache entries."""
        expired_keys = []
        for key, timestamp in self._rpc_cache_ttl.items():
            # Remove entries older than 60 seconds
            if current_time - timestamp > 60:
                expired_keys.append(key)

        for key in expired_keys:
            self._rpc_cache.pop(key, None)
            self._rpc_cache_ttl.pop(key, None)

    def test_rpc_connection(self) -> bool:
        """
        Test if RPC connection is working with secure authentication.

        Returns:
            bool: True if connection is working
        """
        try:
            # Use security manager to prepare test payload
            payload = self._security_manager.prepare_rpc_payload("aria2.getVersion")
            r = session.post(self.rpc_url, json=payload, timeout=0.5)
            
            # Validate response using security manager
            if not self._security_manager.validate_rpc_response(r):
                return False
                
            return r.status_code == 200 and "result" in r.json()
        except Exception:
            return False
