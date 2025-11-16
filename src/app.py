"""
Advanced Aria2 GUI - Main Application Module.

This module contains the main application class for the Advanced Aria2 GUI.

Version: 1.0
Author: Anoop Kumar
License: MIT
"""

from __future__ import annotations

import os
import subprocess
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, List, Optional

try:
    # Try relative imports first (when used as package)
    from .aria2_manager import Aria2Manager
    from .download_manager import DownloadManager
    from .gui_components import GUIComponents
    from .config import ConfigManager
    from .logging_manager import LoggingManager
    from .error_handler import ErrorHandler
    from .file_io import FileIOManager
    from .protocols import (
        ConfigManagerProtocol, LoggerProtocol, ErrorHandlerProtocol,
        FileIOManagerProtocol, Aria2ManagerProtocol, GUIComponentsProtocol,
        DownloadManagerProtocol
    )
    from .constants import MEMORY_CLEANUP_INTERVAL
    from .utils import open_file_explorer
except ImportError:
    # Fall back to absolute imports (when run directly)
    from aria2_manager import Aria2Manager
    from download_manager import DownloadManager
    from gui_components import GUIComponents
    from config import ConfigManager
    from logging_manager import LoggingManager
    from error_handler import ErrorHandler
    from file_io import FileIOManager
    from protocols import (
        ConfigManagerProtocol, LoggerProtocol, ErrorHandlerProtocol,
        FileIOManagerProtocol, Aria2ManagerProtocol, GUIComponentsProtocol,
        DownloadManagerProtocol
    )
    from constants import MEMORY_CLEANUP_INTERVAL
    from utils import open_file_explorer


class AdvancedAria2GUI:
    """Main application class for the Advanced Aria2 GUI."""

    def __init__(self, root: tk.Tk):
        """
        Initialize the application.

        Args:
            root: Root Tkinter window
        """
        self.root = root
        
        # Import version information
        try:
            from .version import APP_NAME, APP_VERSION
        except ImportError:
            from version import APP_NAME, APP_VERSION
            
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        
        # Configure root to use native appearance
        self.root.configure(bg="#F0F0F0")
        
        # Set up dynamic scaling for main window
        self._setup_main_window_scaling()

        # Initialize variables used throughout the app
        self.url_var: tk.StringVar = tk.StringVar()
        self.out_var: tk.StringVar = tk.StringVar()
        self.dir_var: tk.StringVar = tk.StringVar()
        self.cookie_file_var: tk.StringVar = tk.StringVar()

        # Initialize overwrite setting from config
        config = ConfigManager().load_config()
        self.overwrite_var: tk.BooleanVar = tk.BooleanVar(value=config.overwrite_files)
        
        # Initialize component attributes with proper types
        self.config_manager: ConfigManagerProtocol
        self.logging_manager: LoggerProtocol
        self.error_handler: ErrorHandlerProtocol
        self.file_io_manager: FileIOManagerProtocol
        self.aria2_manager: Aria2ManagerProtocol
        self.gui_components: GUIComponentsProtocol
        self.download_manager: DownloadManagerProtocol
        
        # GUI elements
        self.status_var: tk.StringVar = tk.StringVar()
        self.status_bar: ttk.Label
        self.notebook: Optional[ttk.Notebook] = None
        self.advanced_frame: Optional[tk.Frame] = None
        self.tree: Optional[ttk.Treeview] = None
        
        # State variables
        self._aria2_ready: bool = False
        self.aria2_proc: Optional[Any] = None
        self.advanced_tab_built: bool = False


        # Initialize configuration and logging
        self.config_manager = ConfigManager()
        self.logging_manager = LoggingManager(self.config_manager)
        
        # Initialize error handler with user notification callback
        self.error_handler = ErrorHandler(
            self.logging_manager,
            user_callback=self._show_error_dialog
        )
        
        # Initialize components
        self.file_io_manager = FileIOManager(self.logging_manager)
        self.aria2_manager = Aria2Manager(error_handler=self.error_handler, logger=self.logging_manager)
        self.gui_components = GUIComponents(root, self)
        self.download_manager = DownloadManager(self)

        # Show aria2c path in title
        self.root.title(f"Advanced Aria2 GUI - Using: {self.aria2_manager.aria2_path}")

        # Create menubar
        self.gui_components.create_menubar()

        # Status bar
        self.status_bar = ttk.Label(
            root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X, padx=1, pady=1)

        self._setup_aria2()

        # Setup close handler
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def _setup_main_window_scaling(self) -> None:
        """Setup dynamic scaling for the main window."""
        try:
            # Calculate scaled dimensions for main window
            base_width = 900
            base_height = 700
            
            # Get screen dimensions
            screen_width = self.root.winfo_screenwidth()
            screen_height = self.root.winfo_screenheight()
            
            # Calculate scale factor based on screen size
            scale_factor = min(
                screen_width / 1920,  # Base resolution width
                screen_height / 1080  # Base resolution height
            )
            
            # Apply reasonable bounds to scale factor
            scale_factor = max(0.8, min(2.0, scale_factor))
            
            # Calculate scaled dimensions
            scaled_width = int(base_width * scale_factor)
            scaled_height = int(base_height * scale_factor)
            
            # Ensure minimum size
            scaled_width = max(800, scaled_width)
            scaled_height = max(600, scaled_height)
            
            # Center the main window on screen
            x = (screen_width - scaled_width) // 2
            y = (screen_height - scaled_height) // 2
            
            # Set geometry
            self.root.geometry(f"{scaled_width}x{scaled_height}+{x}+{y}")
            
            # Set minimum size
            self.root.minsize(800, 600)
            
        except Exception as e:
            # Fallback to default size if scaling fails
            self.root.geometry("900x700")
            self._log_warning("Failed to setup window scaling, using default size", error=str(e))

    # Cache for aria2 setup to avoid repeated checks
    _aria2_setup_cache = {}

    def _setup_aria2(self) -> None:
        """Setup aria2 binary in a background thread to avoid UI freeze."""
        # Import here to avoid circular imports
        from .aria2_manager import get_latest_aria2_version

        self.status_var.set("Checking for aria2c binary...")

        # Ensure bin directory exists
        os.makedirs(self.aria2_manager.bin_dir, exist_ok=True)

        # Check cache first
        cache_key = str(self.aria2_manager.aria2_path)
        if cache_key in AdvancedAria2GUI._aria2_setup_cache:
            self.status_var.set(
                f"aria2c found (cached): {self.aria2_manager.aria2_path}"
            )
            self._aria2_ready = True
            self.root.after_idle(
                self._on_aria2_ready
            )  # Use after_idle for better responsiveness
            return

        if self.aria2_manager.aria2_exists():
            self.status_var.set(f"aria2c found: {self.aria2_manager.aria2_path}")
            self._aria2_ready = True
            # Cache the result
            AdvancedAria2GUI._aria2_setup_cache[cache_key] = True
            self.root.after_idle(
                self._on_aria2_ready
            )  # Use after_idle for better responsiveness
            return

        def on_progress(msg: str) -> None:
            """Callback for progress updates."""
            self.root.after_idle(lambda: self.status_var.set(msg))

        def on_error(msg: str) -> None:
            """Callback for error messages."""

            def show_error() -> None:
                """Display error message in a dialog and status bar."""
                messagebox.showerror("aria2c Setup Error", msg)
                self.status_var.set(msg)

            self.root.after_idle(show_error)

        def setup_thread() -> None:
            """Background thread for aria2 setup."""
            try:
                # Use cached version info if available
                version_num, _ = get_latest_aria2_version()
                self.root.after_idle(
                    lambda: self.status_var.set(
                        f"aria2c not found. Downloading latest version ("
                        f"{version_num})..."
                    )
                )

                # Start a progress update thread to keep UI responsive
                progress_stop_event = threading.Event()

                def progress_updater():
                    """Update progress indicator with animated dots."""
                    dots = 0
                    while not progress_stop_event.is_set():
                        dots = (dots + 1) % 4
                        self.root.after_idle(
                            lambda d=dots: self.status_var.set(
                                f"Downloading aria2c{('.' * d):<4}"
                            )
                        )
                        time.sleep(0.5)

                progress_thread = threading.Thread(target=progress_updater, daemon=True)
                progress_thread.start()

                try:
                    ok = self.aria2_manager.download_and_extract_aria2(
                        progress_callback=on_progress, error_callback=on_error
                    )
                finally:
                    # Stop the progress updater
                    progress_stop_event.set()
                    progress_thread.join(timeout=1.0)

                self._aria2_ready = ok
                if ok:
                    # Cache the result
                    AdvancedAria2GUI._aria2_setup_cache[cache_key] = True
                    self.root.after_idle(
                        lambda: self.status_var.set(
                            f"aria2c {version_num} setup complete: "
                            f"{self.aria2_manager.aria2_path}"
                        )
                    )
                    self.root.after_idle(self._on_aria2_ready)
                else:
                    self.root.after_idle(
                        lambda: self.status_var.set("aria2c setup failed.")
                    )
            except Exception as error:
                self.root.after_idle(
                    lambda err=error: self.status_var.set(f"Setup failed: {err}")
                )

        # Show initial status
        self.status_var.set("Setting up aria2c...")
        threading.Thread(target=setup_thread, daemon=True).start()

    def _on_aria2_ready(self) -> None:
        """Called when aria2c is ready - build the full UI."""
        if not self._aria2_ready:
            return

        # Start aria2c in a separate thread to avoid UI freeze
        def start_aria2_and_ui() -> None:
            """Start aria2c and build UI in background thread."""
            try:
                # Update UI to show progress
                self.root.after_idle(lambda: self.status_var.set("Starting aria2c..."))

                # Start aria2c process with optimized settings
                self.aria2_proc = self.aria2_manager.start_aria2()

                # Now build the UI in the main thread FIRST
                self.root.after_idle(self._build_ui)
                
                # Test RPC connection and start polling AFTER UI is built (with a small delay)
                self.root.after(1000, self._start_polling_with_test)
                self._log_debug("aria2c started successfully")
            except Exception as e:
                self._log_error(e, "Failed to start aria2c")
                self.root.after_idle(
                    lambda err=e: messagebox.showerror(
                        "Error", f"Failed to start aria2c: {err}"
                    )
                )

        threading.Thread(target=start_aria2_and_ui, daemon=True).start()

    def _start_polling_with_test(self) -> None:
        """Test RPC connection before starting polling."""
        try:
            # Test RPC connection
            version = self.aria2_manager.aria2_rpc("aria2.getVersion")
            if version:
                self._log_info("RPC connection test successful", version=version.get('version', 'unknown'))
                self.download_manager.start_polling()
                self.status_var.set("Ready. Download polling active.")
            else:
                self._log_warning("RPC connection test failed - polling disabled")
                self.status_var.set("Ready. RPC connection failed - downloads may not update.")
        except Exception as e:
            self._log_error(e, "RPC connection test")
            self.status_var.set("Ready. RPC test failed - downloads may not update.")

    def _build_ui(self) -> None:
        """Build the main UI components."""
        self.status_var.set("Building main UI...")

        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Downloads Tab (built immediately)
        basic_downloads_frame = tk.Frame(self.notebook, bg="SystemButtonFace")
        self.notebook.add(basic_downloads_frame, text="Downloads")

        # Update status before building the tab
        self.status_var.set("Building Downloads tab...")
        self.root.update_idletasks()

        self.gui_components.build_basic_downloads_tab(basic_downloads_frame)
        self.status_var.set("Downloads tab ready.")

        # Advanced Settings Tab (lazy-load)
        self.advanced_frame = tk.Frame(self.notebook, bg="SystemButtonFace")
        self.notebook.add(self.advanced_frame, text="Advanced Settings")
        self.advanced_tab_built = False

        # Defer all remaining UI building to improve initial responsiveness
        self.root.after(200, self._build_remaining_ui)

        # Set status to indicate the app is ready for use
        self.status_var.set("Ready. Aria2c is running.")

    def _build_remaining_ui(self) -> None:
        """Build non-essential UI elements."""


        # Bind tab change event
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        # Schedule additional optimizations
        self.root.after(500, self._optimize_memory)

    def _optimize_memory(self) -> None:
        """Perform memory optimizations after UI is built."""
        # Force garbage collection
        import gc

        gc.collect()

        # Update status
        self.status_var.set("Ready. Aria2c is running.")

        # Schedule next optimization
        self.root.after(int(MEMORY_CLEANUP_INTERVAL * 1000), self._optimize_memory)

    def _on_tab_changed(self, event: tk.Event) -> None:
        """
        Handle tab change events.

        Args:
            event: Tab change event
        """
        tab_id = event.widget.select()
        tab_text = event.widget.tab(tab_id, "text")

        if tab_text == "Advanced Settings" and not self.advanced_tab_built:
            self.status_var.set("Building Advanced Settings tab...")
            if self.advanced_frame:
                self.gui_components.build_advanced_auth_tab(self.advanced_frame)
                self.advanced_tab_built = True
                self.status_var.set("Advanced Settings tab ready.")

        else:
            self.status_var.set(f"{tab_text} tab selected.")

    def get_default_download_dir(self) -> str:
        """
        Get default download directory with robust error handling.

        Returns:
            str: Path to default download directory
        """
        try:
            # Use FileIOManager to get safe download directory
            return self.file_io_manager.get_safe_download_directory()
        except OSError as error:
            # This should rarely happen due to multiple fallbacks in FileIOManager
            self._log_error(error, "All download directory options failed")
            # Final emergency fallback to current working directory
            fallback_path = os.getcwd()
            self._log_warning("Using current working directory as final fallback", path=fallback_path)
            return fallback_path

    def _log_debug(self, message: str, **context) -> None:
        """
        Log debug message with optional context.

        Args:
            message: Debug message
            **context: Additional context information
        """
        self.logging_manager.debug(message, **context)
    
    def _log_info(self, message: str, **context) -> None:
        """
        Log info message with optional context.

        Args:
            message: Info message
            **context: Additional context information
        """
        self.logging_manager.info(message, **context)
    
    def _log_warning(self, message: str, **context) -> None:
        """
        Log warning message with optional context.

        Args:
            message: Warning message
            **context: Additional context information
        """
        self.logging_manager.warning(message, **context)
    
    def _log_error(self, error: Exception, operation: str, **context) -> None:
        """
        Log error with full context.

        Args:
            error: Exception that occurred
            operation: Operation that failed
            **context: Additional context information
        """
        self.logging_manager.log_error(error, operation, context)

    # File operations


    def start_download(self) -> None:
        """Start a new download."""
        self.status_var.set("Starting download...")
        self.download_manager.start_download()
        self.status_var.set("Download started.")

    def clear_completed(self) -> None:
        """Clear completed downloads."""
        self.status_var.set("Clearing completed downloads...")

        # Get all active, waiting, and stopped downloads
        stopped = (
            self.aria2_manager.aria2_rpc(
                "aria2.tellStopped", [0, 100, ["gid", "status"]]
            )
            or []
        )

        # Find completed downloads
        completed_gids = []
        for download in stopped:
            if download.get("status") == "complete":
                completed_gids.append(download.get("gid"))

        # Remove them from aria2
        completed_count = 0
        for gid in completed_gids:
            try:
                self.aria2_manager.aria2_rpc("aria2.removeDownloadResult", [gid])
                completed_count += 1
            except Exception as error:
                self._log_error(error, "Failed to clear completed download", gid=gid)

        # Update the UI
        if hasattr(self.download_manager, "refresh_downloads"):
            self.download_manager.refresh_downloads()

        self._log_debug("Cleared completed downloads from view", count=completed_count)
        self.status_var.set("Completed downloads cleared.")

    def open_download_folder(self) -> None:
        """Open the download folder in file explorer with security validation."""
        self.status_var.set("Opening download folder...")
        download_dir = (
            self.dir_var.get().strip()
            if self.dir_var.get().strip()
            else self.get_default_download_dir()
        )

        # Security validation: ensure path is safe
        try:
            # Validate and sanitize the directory path
            is_valid, error_msg = self.file_io_manager.validate_directory_path(download_dir, "folder opening")
            if not is_valid:
                self._log_warning("Invalid directory path for opening", path=download_dir, error=error_msg)
                messagebox.showerror("Invalid Path", error_msg)
                self.status_var.set("Invalid download folder path.")
                return
            
            # Resolve and normalize the path to prevent traversal attacks
            safe_path = os.path.abspath(os.path.realpath(download_dir))
            
            # Additional security check: ensure the resolved path is still within expected bounds
            if not os.path.exists(safe_path):
                messagebox.showwarning("Warning", f"Download folder does not exist: {safe_path}")
                self.status_var.set("Download folder does not exist.")
                return
            
            if not os.path.isdir(safe_path):
                messagebox.showerror("Error", f"Path is not a directory: {safe_path}")
                self.status_var.set("Invalid download folder.")
                return

            # Open folder using secure subprocess calls
            try:
                open_file_explorer(safe_path)
                self._log_debug("Opened download folder", path=safe_path)
                self.status_var.set("Download folder opened.")
                
            except (FileNotFoundError, subprocess.TimeoutExpired, subprocess.SubprocessError) as error:
                error_msg = f"Cannot open folder: {error}"
                self._log_error(error, "Error opening folder")
                self.status_var.set(error_msg)
                messagebox.showerror("Error", error_msg)
                
        except Exception as e:
            self._log_error(e, "Error validating download folder path")
            self.status_var.set("Error validating folder path.")
            messagebox.showerror("Error", f"Cannot validate folder path: {e}")

    # Path validation methods
    def validate_download_directory(self, path: str) -> bool:
        """Simple directory validation."""
        return os.path.isdir(path) if path and path.strip() else True
    
    def validate_cookie_file(self, path: str) -> bool:
        """Simple cookie file validation."""
        return os.path.isfile(path) if path and path.strip() else True

    # File picker methods
    def _pick_dir(self) -> None:
        """Pick a directory using file dialog."""
        d = filedialog.askdirectory(initialdir=self.dir_var.get())
        if d:
            if self.validate_download_directory(d):
                self.dir_var.set(d)
                self._log_debug("Download directory selected", path=d)

    def _pick_cookie_file(self) -> None:
        """Pick a cookie file using file dialog."""
        f = filedialog.askopenfilename(
            title="Select Cookie File",
            filetypes=[("Cookie files", "*.txt"), ("All files", "*.*")],
        )
        if f:
            if self.validate_cookie_file(f):
                self.cookie_file_var.set(f)
                self._log_debug("Cookie file selected", path=f)

    def _add_torrent(self) -> None:
        """Add a torrent file for download."""
        f = filedialog.askopenfilename(
            title="Select Torrent File",
            filetypes=[("Torrent files", "*.torrent"), ("All files", "*.*")],
        )
        if f:
            # Validate torrent file
            is_valid, error_msg = self.file_io_manager.validate_file_path(f, "torrent file")
            if not is_valid:
                messagebox.showerror("Invalid Torrent File", error_msg)
                self._log_warning("Invalid torrent file selected", path=f, error=error_msg)
                return
            
            self._log_debug("Torrent file selected", path=f)
            self.download_manager.start_download(torrent_file=f)

    # Download control methods
    def _start_download(
        self, torrent_file: Optional[str] = None, metalink_file: Optional[str] = None
    ) -> None:
        """
        Start a download.

        Args:
            torrent_file: Path to torrent file
            metalink_file: Path to metalink file
        """
        self.download_manager.start_download(
            torrent_file=torrent_file, metalink_file=metalink_file
        )

    def _pause_selected(self) -> None:
        """Pause selected downloads."""
        self.download_manager.pause_selected()

    def _resume_selected(self) -> None:
        """Resume selected downloads."""
        self.download_manager.resume_selected()

    def _remove_selected(self) -> None:
        """Remove selected downloads."""
        self.download_manager.remove_selected()

    def _clear_selected(self) -> None:
        """Clear selected downloads."""
        self.download_manager.clear_selected()

    def _show_error_dialog(self, title: str, message: str) -> None:
        """
        Show error dialog to user.
        
        Args:
            title: Dialog title
            message: Error message to display
        """
        try:
            # Schedule dialog display in main thread
            self.root.after_idle(lambda: messagebox.showerror(title, message))
        except Exception as e:
            # Fallback if GUI is not available
            print(f"Error dialog failed: {title} - {message}")
            print(f"Dialog error: {e}")

    def on_close(self) -> None:
        """Handle application shutdown with proper cleanup."""
        try:
            self._log_info("Shutting down Advanced Aria2 GUI")

            # Stop polling first
            if hasattr(self, "download_manager"):
                self._log_info("Stopping download polling")
                self.download_manager.stop_polling()

            # Stop aria2c process
            if hasattr(self, "aria2_manager"):
                self._log_info("Stopping aria2c process")
                self.aria2_manager.stop_aria2()

            # Force kill any remaining aria2c processes
            try:
                import psutil

                for proc in psutil.process_iter(["pid", "name"]):
                    if proc.info["name"] and "aria2c" in proc.info["name"].lower():
                        self._log_info("Force killing aria2c process", pid=proc.info['pid'])
                        proc.kill()
            except ImportError:
                self._log_warning("psutil not available, skipping force cleanup")
            except Exception as error:
                self._log_error(error, "Error during force cleanup")

            self._log_info("Shutdown complete")

        except Exception as error:
            print(f"Error during shutdown: {error}")
        finally:
            # Always destroy the window
            self.root.destroy()
