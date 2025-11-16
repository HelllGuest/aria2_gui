"""
Download Manager Module - Handles download operations and status tracking.

Version: 1.0
Author: Anoop Kumar
License: MIT
"""

from __future__ import annotations

import base64
import os
import threading
import time
from tkinter import messagebox
from typing import Any, Dict, List, Optional, Set
try:
    from .error_handler import ErrorSeverity
    from .constants import (
        MAX_DOWNLOAD_HISTORY, ACTIVE_POLLING_INTERVAL, IDLE_POLLING_INTERVAL,
        MEMORY_CLEANUP_INTERVAL
    )
    from .utils import format_file_size, format_speed, validate_numeric_input, format_time_duration, calculate_eta
except ImportError:
    from error_handler import ErrorSeverity
    from constants import (
        MAX_DOWNLOAD_HISTORY, ACTIVE_POLLING_INTERVAL, IDLE_POLLING_INTERVAL,
        MEMORY_CLEANUP_INTERVAL
    )
    from utils import format_file_size, format_speed, validate_numeric_input, format_time_duration, calculate_eta


class DownloadManager:
    """Manages download operations and status tracking with thread safety."""

    def __init__(self, app: Any):
        """
        Initialize DownloadManager.

        Args:
            app: Parent application instance
        """
        self.app = app
        self.downloads: Dict[str, Dict[str, str]] = {}  # gid -> info
        self._polling: bool = False
        self._clearing: bool = False  # Flag to prevent repopulation during clear
        self._last_update_time: float = 0
        self._last_refresh_time: float = 0
        self._completed_gids: Set[str] = set()  # Track completed downloads
        self._download_start_times: Dict[str, float] = {}  # Track when downloads started
        
        # Thread safety
        self._downloads_lock = threading.Lock()
        self._polling_lock = threading.Lock()
        
        # Get error handler from app if available
        self.error_handler = getattr(app, 'error_handler', None)

    def start_polling(self) -> None:
        """Start polling for download status."""
        self._polling = True
        threading.Thread(target=self._poll_status, daemon=True).start()

    def stop_polling(self) -> None:
        """Stop polling for download status."""
        self._polling = False

    def _poll_status(self) -> None:
        """
        Poll aria2 for download status.

        Uses adaptive polling interval based on download activity.
        Implements caching and memory management for performance.
        """
        polling_interval = IDLE_POLLING_INTERVAL
        last_active_time = time.time()
        last_poll_time = time.time()
        consecutive_errors = 0

        # Cache for RPC calls to reduce load
        rpc_cache = {}
        rpc_cache_ttl = {}
        last_cleanup_time = time.time()

        while self._polling:
            try:
                # Skip polling if we're in the middle of clearing
                if self._clearing:
                    time.sleep(0.5)
                    continue

                current_time = time.time()

                # Determine if we need to poll based on activity
                if rpc_cache.get("active"):
                    # More frequent polling for active downloads
                    if current_time - last_poll_time < ACTIVE_POLLING_INTERVAL:
                        time.sleep(0.1)  # Short sleep to avoid CPU spinning
                        continue
                else:
                    # Less frequent polling for idle state
                    idle_time = current_time - last_active_time
                    adaptive_interval = min(
                        10.0, IDLE_POLLING_INTERVAL * (1 + idle_time / 60)
                    )
                    if current_time - last_poll_time < adaptive_interval:
                        time.sleep(0.1)  # Short sleep to avoid CPU spinning
                        continue

                # Update last poll time
                last_poll_time = current_time

                # Get download status from aria2 with caching
                # Use a longer cache TTL for stopped downloads (they don't change often)
                active = []
                waiting = []
                stopped = []
                
                try:
                    active = (
                        self.app.aria2_manager.aria2_rpc(
                            "aria2.tellActive",
                            [
                                [
                                    "gid",
                                    "status",
                                    "completedLength",
                                    "totalLength",
                                    "downloadSpeed",
                                    "files",
                                ]
                            ]
                        )
                        or []
                    )
                except Exception as e:
                    if hasattr(self.app, '_log_debug'):
                        self.app._log_debug(f"aria2.tellActive failed: {e}")

                try:
                    waiting = (
                        self.app.aria2_manager.aria2_rpc(
                            "aria2.tellWaiting",
                            [
                                0,
                                100,
                                [
                                    "gid",
                                    "status",
                                    "completedLength",
                                    "totalLength",
                                    "downloadSpeed",
                                    "files",
                                ],
                            ]
                        )
                        or []
                    )
                except Exception as e:
                    if hasattr(self.app, '_log_debug'):
                        self.app._log_debug(f"aria2.tellWaiting failed: {e}")

                try:
                    # Limit the number of stopped downloads to prevent memory issues
                    stopped = (
                        self.app.aria2_manager.aria2_rpc(
                            "aria2.tellStopped",
                            [
                                0,
                                MAX_DOWNLOAD_HISTORY,
                                [
                                    "gid",
                                    "status",
                                    "completedLength",
                                    "totalLength",
                                    "downloadSpeed",
                                    "files",
                                ],
                            ]
                        )
                        or []
                    )
                except Exception as e:
                    if hasattr(self.app, '_log_debug'):
                        self.app._log_debug(f"aria2.tellStopped failed: {e}")

                # Update cache for activity detection
                rpc_cache["active"] = bool(active)

                # Get the current state of downloads
                old_downloads = self.downloads.copy()

                # Update downloads with new information
                self._update_downloads(active + waiting + stopped)

                # Check if anything changed
                if self.downloads != old_downloads:
                    self.app.root.after_idle(self._refresh_table)

                # Determine polling interval based on activity
                if active:
                    last_active_time = time.time()
                    # More frequent polling when downloads are active
                    polling_interval = ACTIVE_POLLING_INTERVAL
                else:
                    # Less frequent polling when idle
                    # Adaptive polling based on idle time
                    idle_time = time.time() - last_active_time
                    adaptive_interval = min(
                        10.0, IDLE_POLLING_INTERVAL * (1 + idle_time / 60)
                    )
                    polling_interval = adaptive_interval

                # Reset error counter on success
                consecutive_errors = 0

                # Memory cleanup every MEMORY_CLEANUP_INTERVAL seconds
                current_time = time.time()
                if current_time - last_cleanup_time > MEMORY_CLEANUP_INTERVAL:
                    self._cleanup_memory()
                    last_cleanup_time = current_time

            except Exception as error:
                if self.error_handler:
                    self.error_handler.handle_error(
                        error, "download status polling", "download_manager", ErrorSeverity.LOW
                    )
                else:
                    self.app._log_debug(f"Poll error: {error}")
                # Increase error counter and back off exponentially
                consecutive_errors += 1
                # Use longer interval after error with exponential backoff
                polling_interval = min(
                    30.0, IDLE_POLLING_INTERVAL * (2**consecutive_errors)
                )

            # Sleep for the determined interval
            time.sleep(polling_interval)

    def _refresh_table(self) -> None:
        """
        Refresh the downloads table with current download information.

        Implements debouncing to avoid too frequent updates and preserves
        user selection during refresh.
        """
        # Check if tree exists before trying to update it
        if not hasattr(self.app, 'tree') or self.app.tree is None:
            return
            
        # Debounce to avoid too frequent updates
        current_time = time.time()
        if (
            hasattr(self, "_last_refresh_time")
            and current_time - self._last_refresh_time < 0.5
        ):  # Max 2 updates/sec
            return
        self._last_refresh_time = current_time

        try:
            # Get current selection to restore it after refresh
            selected_items = self.app.tree.selection()

            # Get current items in the tree
            current_items = set(self.app.tree.get_children())

            # Track which items need to be updated
            to_add = []
            to_update = []
            to_remove = []

            # Find items to add, update, or remove
            for gid, info in self.downloads.items():
                vals = (
                    info.get("url", ""),
                    info.get("file", ""),
                    info.get("progress", ""),
                    info.get("speed", ""),
                    info.get("status", ""),
                    info.get("size", ""),
                    info.get("elapsed", ""),
                    info.get("eta", ""),
                )

                if gid in current_items:
                    # Item exists, check if it needs updating
                    current_vals = self.app.tree.item(gid, "values")
                    if current_vals != vals:
                        to_update.append((gid, vals))
                    current_items.remove(gid)
                else:
                    # New item
                    to_add.append((gid, vals))

            # Remaining items in current_items need to be removed
            to_remove = list(current_items)

            # Apply changes in batches to improve performance
            if to_remove:
                self.app.tree.delete(*to_remove)

            for gid, vals in to_add:
                self.app.tree.insert("", "end", iid=gid, values=vals)

            for gid, vals in to_update:
                self.app.tree.item(gid, values=vals)

            # Restore selection if items still exist
            for item in selected_items:
                if self.app.tree.exists(item):
                    self.app.tree.selection_add(item)

        except Exception as e:
            self.app._log_debug(f"Error refreshing table: {e}")

    def refresh_downloads(self) -> None:
        """
        Refresh download information from aria2 and update the UI.

        This is a public method that can be called from outside to force a refresh.
        """
        # Force a refresh of download information
        try:
            # Get download status from aria2
            active = (
                self.app.aria2_manager.aria2_rpc(
                    "aria2.tellActive",
                    [
                        [
                            "gid",
                            "status",
                            "completedLength",
                            "totalLength",
                            "downloadSpeed",
                            "files",
                        ]
                    ],
                )
                or []
            )

            waiting = (
                self.app.aria2_manager.aria2_rpc(
                    "aria2.tellWaiting",
                    [
                        0,
                        100,
                        [
                            "gid",
                            "status",
                            "completedLength",
                            "totalLength",
                            "downloadSpeed",
                            "files",
                        ],
                    ],
                )
                or []
            )

            stopped = (
                self.app.aria2_manager.aria2_rpc(
                    "aria2.tellStopped",
                    [
                        0,
                        MAX_DOWNLOAD_HISTORY,
                        [
                            "gid",
                            "status",
                            "completedLength",
                            "totalLength",
                            "downloadSpeed",
                            "files",
                        ],
                    ],
                )
                or []
            )

            # Update the downloads dictionary
            self._update_downloads(active + waiting + stopped)

            # Refresh the UI
            self._refresh_table()

        except Exception as error:
            if self.error_handler:
                self.error_handler.handle_error(
                    error, "refresh downloads", "download_manager", ErrorSeverity.MEDIUM
                )
            else:
                self.app._log_debug(f"Error refreshing downloads: {error}")

    def _update_downloads(self, download_list: List[Dict[str, Any]]) -> None:
        """
        Update the downloads dictionary with the latest information.
        Thread-safe implementation.

        Args:
            download_list: List of download dictionaries from aria2 RPC
        """
        with self._downloads_lock:
            for download in download_list:
                gid = download.get("gid", "")
                if not gid:
                    continue

                # Calculate progress percentage
                completed = int(download.get("completedLength", "0"))
                total = int(download.get("totalLength", "0"))

                if total > 0:
                    progress_percent = (completed * 100) // total
                    progress = f"{progress_percent}%"
                else:
                    progress = "0%"

                # Format speed and file size using utility functions
                speed = int(download.get("downloadSpeed", "0"))
                speed_str = format_speed(speed)
                size_str = format_file_size(total) if total > 0 else "Unknown"

                # Track download start time
                current_time = time.time()
                status = download.get("status", "unknown")
                
                if gid not in self._download_start_times and status == "active":
                    self._download_start_times[gid] = current_time
                
                # Calculate elapsed time
                elapsed_str = "0s"
                if gid in self._download_start_times:
                    elapsed_seconds = int(current_time - self._download_start_times[gid])
                    elapsed_str = format_time_duration(elapsed_seconds)
                
                # Calculate ETA based on status
                eta_str = "Unknown"
                if status == "active" and speed > 0:
                    eta_str = calculate_eta(completed, total, speed)
                elif status == "complete":
                    eta_str = "Complete"
                elif status == "paused":
                    eta_str = "Paused"
                elif status == "error":
                    eta_str = "Error"
                    self.app.root.after_idle(
                        lambda gid=gid: self.show_error_message(gid)
                    )
                elif status == "removed":
                    eta_str = "Removed"
                elif status == "waiting":
                    eta_str = "Waiting"

                # Get filename from files array
                filename = ""
                files = download.get("files", [])
                if files and len(files) > 0:
                    path = files[0].get("path", "")
                    if path:
                        filename = os.path.basename(path)

                # Update downloads dictionary with enhanced information
                self.downloads[gid] = {
                    "url": download.get("bittorrent", {}).get("info", {}).get("name", "")
                    or filename
                    or "Unknown",
                    "file": filename,
                    "progress": progress,
                    "speed": speed_str,
                    "status": status,
                    "size": size_str,
                    "elapsed": elapsed_str,
                    "eta": eta_str,
                }

                # Track completed downloads
                if download.get("status") == "complete":
                    self._completed_gids.add(gid)

            # Limit the size of completed downloads set
            if len(self._completed_gids) > MAX_DOWNLOAD_HISTORY:
                # Remove oldest completed downloads
                oldest_gids = list(self._completed_gids)[:-MAX_DOWNLOAD_HISTORY]
                for old_gid in oldest_gids:
                    self._completed_gids.discard(old_gid)

            # Remove downloads that are no longer in aria2's list
            # but keep completed downloads in our history
            for gid in list(self.downloads.keys()):
                if gid not in [d.get("gid", "") for d in download_list]:
                    if gid not in self._completed_gids:
                        self.downloads.pop(gid)

    def start_download(
        self, torrent_file: Optional[str] = None, metalink_file: Optional[str] = None
    ) -> None:
        """
        Start a new download with comprehensive input validation.

        Args:
            torrent_file: Path to torrent file
            metalink_file: Path to metalink file
        """
        # Validate URLs if not using torrent/metalink
        if not torrent_file and not metalink_file:
            if not hasattr(self.app, 'url_var') or not self.app.url_var.get().strip():
                messagebox.showerror("Error", "Please enter a URL to download")
                return
            
            urls = self.app.url_var.get().strip().split('\n')
            validated_urls = []
            
            for url in urls:
                url = url.strip()
                if not url:
                    continue
                    
                # Basic URL validation
                if not self._validate_url(url):
                    messagebox.showerror("Error", f"Invalid URL: {url}")
                    return
                    
                validated_urls.append(url)
            
            if not validated_urls:
                messagebox.showerror("Error", "No valid URLs found")
                return

        # Build options dictionary
        options: Dict[str, str] = {}

        # Basic options with validation
        download_dir = ""
        if hasattr(self.app, "dir_var") and self.app.dir_var.get().strip():
            download_dir = self.app.dir_var.get().strip()
            if not self.app.validate_download_directory(download_dir):
                return  # Validation failed, error already shown
            options["dir"] = download_dir
        else:
            # Use default download directory
            download_dir = self.app.get_default_download_dir()
            options["dir"] = download_dir
        
        # Check for existing files and warn user
        filename = ""
        if hasattr(self.app, "out_var") and self.app.out_var.get().strip():
            filename = self.app.out_var.get().strip()
            options["out"] = filename
            
            # Check for existing files and warn user (unless overwrite is enabled)
            if download_dir and filename:
                # Check if overwrite mode is enabled
                overwrite_enabled = hasattr(self.app, "overwrite_var") and self.app.overwrite_var.get()
                
                exists, exact_path, similar_files = self.app.file_io_manager.check_file_exists_in_directory(
                    download_dir, filename
                )
                
                if exists and exact_path:
                    if overwrite_enabled:
                        # Overwrite mode is enabled - just log and continue
                        self.app._log_info("Overwriting existing file (overwrite mode enabled)", 
                                         filename=filename, existing_path=exact_path)
                    else:
                        # Show warning dialog
                        file_info = self.app.file_io_manager.get_file_info(exact_path)
                        
                        warning_msg = f"A file named '{filename}' already exists in the download directory."
                        if file_info:
                            warning_msg += f"\n\nExisting file details:"
                            warning_msg += f"\nSize: {file_info['size_human']}"
                            warning_msg += f"\nModified: {file_info['modified_human']}"
                        
                        warning_msg += f"\n\nDo you want to continue? The existing file may be overwritten or renamed by aria2c."
                        warning_msg += f"\n\nTip: Enable 'Overwrite existing files without asking' to skip this dialog."
                        
                        if not messagebox.askyesno("File Already Exists", warning_msg, icon="warning"):
                            return  # User chose not to continue
                        
                        self.app._log_info("User confirmed download despite existing file", 
                                         filename=filename, existing_path=exact_path)
                
                elif similar_files and not overwrite_enabled:
                    # Only warn about similar files if overwrite mode is disabled
                    similar_list = "\n".join(similar_files[:3])  # Show max 3 similar files
                    more_text = f"\n... and {len(similar_files) - 3} more" if len(similar_files) > 3 else ""
                    
                    warning_msg = f"Similar files found in the download directory:\n\n{similar_list}{more_text}"
                    warning_msg += f"\n\nDo you want to continue downloading '{filename}'?"
                    warning_msg += f"\n\nTip: Enable 'Overwrite existing files without asking' to skip this dialog."
                    
                    if not messagebox.askyesno("Similar Files Found", warning_msg, icon="info"):
                        return  # User chose not to continue
                    
                    self.app._log_info("User confirmed download despite similar files", 
                                     filename=filename, similar_files=similar_files)
                elif similar_files and overwrite_enabled:
                    # Just log similar files when overwrite mode is enabled
                    self.app._log_info("Similar files found but continuing (overwrite mode enabled)", 
                                     filename=filename, similar_files=similar_files)

        # Connection options with enhanced validation
        if hasattr(self.app, "split_var") and self.app.split_var.get().strip():
            is_valid, error_msg = validate_numeric_input(self.app.split_var.get(), 1, 100)
            if not is_valid:
                messagebox.showerror("Error", f"Split connections: {error_msg}")
                return
            options["split"] = self.app.split_var.get().strip()

        if hasattr(self.app, "max_conn_var") and self.app.max_conn_var.get().strip():
            is_valid, error_msg = validate_numeric_input(self.app.max_conn_var.get(), 1, 16)
            if not is_valid:
                messagebox.showerror("Error", f"Max connections: {error_msg}")
                return
            options["max-connection-per-server"] = self.app.max_conn_var.get().strip()

        # Min split size with enhanced validation
        if hasattr(self.app, "min_split_var") and self.app.min_split_var.get().strip():
            min_split = self.app.min_split_var.get().strip().upper()
            
            # Validate format (number + K/M/G)
            if not min_split:
                pass  # Empty is OK, will use default
            elif min_split.endswith(("K", "M", "G")):
                size_part = min_split[:-1]
                if not size_part.isdigit():
                    messagebox.showerror("Error", "Invalid min split size format. Use number + K/M/G (e.g., 20M)")
                    return
                
                # Validate reasonable size limits
                size_val = int(size_part)
                suffix = min_split[-1]
                
                # Convert to bytes for validation
                multipliers = {"K": 1024, "M": 1024*1024, "G": 1024*1024*1024}
                size_bytes = size_val * multipliers[suffix]
                
                # Reasonable limits: 1KB to 1GB
                if not (1024 <= size_bytes <= 1024*1024*1024):
                    messagebox.showerror("Error", "Min split size must be between 1K and 1G")
                    return
                    
                options["min-split-size"] = min_split
            else:
                messagebox.showerror("Error", "Invalid min split size format. Use number + K/M/G (e.g., 20M)")
                return

        # Advanced options
        if hasattr(self.app, "alloc_var"):
            options["file-allocation"] = self.app.alloc_var.get()

        # Concurrent downloads validation
        try:
            if hasattr(self.app, "concurrent_var") and self.app.concurrent_var.get().strip():
                concurrent_str = self.app.concurrent_var.get().strip()
                if not concurrent_str.isdigit():
                    messagebox.showerror("Error", "Max concurrent downloads must be a positive integer")
                    return
                concurrent = int(concurrent_str)
                if not (1 <= concurrent <= 50):  # Reduced upper limit for stability
                    messagebox.showerror("Error", "Max concurrent downloads must be between 1 and 50")
                    return
                options["max-concurrent-downloads"] = str(concurrent)
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid concurrent downloads setting: {e}")
            return
        except Exception as e:
            messagebox.showerror("Error", f"Error validating concurrent downloads: {e}")
            return

        # Speed limits with enhanced validation
        try:
            if hasattr(self.app, "dl_speed_var") and self.app.dl_speed_var.get().strip():
                dl_speed_str = self.app.dl_speed_var.get().strip()
                if dl_speed_str != "0":  # Allow 0 for unlimited
                    if not dl_speed_str.isdigit():
                        messagebox.showerror("Error", "Download speed limit must be a positive integer (bytes/sec)")
                        return
                    dl_speed = int(dl_speed_str)
                    # Reasonable limits: 1KB/s to 1GB/s
                    if not (0 <= dl_speed <= 1024*1024*1024):
                        messagebox.showerror("Error", "Download speed limit must be between 0 and 1073741824 bytes/sec")
                        return
                    if dl_speed > 0:
                        options["max-download-limit"] = str(dl_speed)
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid download speed limit: {e}")
            return
        except Exception as e:
            messagebox.showerror("Error", f"Error validating download speed: {e}")
            return

        try:
            if hasattr(self.app, "ul_speed_var") and self.app.ul_speed_var.get().strip():
                ul_speed_str = self.app.ul_speed_var.get().strip()
                if ul_speed_str != "0":  # Allow 0 for unlimited
                    if not ul_speed_str.isdigit():
                        messagebox.showerror("Error", "Upload speed limit must be a positive integer (bytes/sec)")
                        return
                    ul_speed = int(ul_speed_str)
                    # Reasonable limits: 1KB/s to 100MB/s (upload is typically lower)
                    if not (0 <= ul_speed <= 100*1024*1024):
                        messagebox.showerror("Error", "Upload speed limit must be between 0 and 104857600 bytes/sec")
                        return
                    if ul_speed > 0:
                        options["max-upload-limit"] = str(ul_speed)
        except ValueError as e:
            messagebox.showerror("Error", f"Invalid upload speed limit: {e}")
            return
        except Exception as e:
            messagebox.showerror("Error", f"Error validating upload speed: {e}")
            return

        # Authentication
        if hasattr(self.app, "http_user_var") and self.app.http_user_var.get().strip():
            options["http-user"] = self.app.http_user_var.get().strip()
        if hasattr(self.app, "http_pass_var") and self.app.http_pass_var.get().strip():
            options["http-passwd"] = self.app.http_pass_var.get().strip()

        if (
            hasattr(self.app, "cookie_file_var")
            and self.app.cookie_file_var.get().strip()
        ):
            cookie_file = self.app.cookie_file_var.get().strip()
            if not self.app.validate_cookie_file(cookie_file):
                return  # Validation failed, error already shown
            if os.path.exists(cookie_file):
                options["load-cookies"] = cookie_file
            else:
                messagebox.showerror("Error", f"Cookie file not found: {cookie_file}")
                return

        # Start download based on type
        gid = None

        if torrent_file:
            self.app._log_debug(f"Adding torrent download: {torrent_file}")
            # Validate torrent file path
            is_valid, error_msg = self.app.file_io_manager.validate_file_path(torrent_file, "torrent file")
            if not is_valid:
                messagebox.showerror("Invalid Torrent File", error_msg)
                self.app._log_warning("Invalid torrent file", path=torrent_file, error=error_msg)
                return
            
            # Check if torrent file exists
            if not os.path.exists(torrent_file):
                error_msg = f"Torrent file not found: {torrent_file}"
                messagebox.showerror("Error", error_msg)
                self.app._log_debug(f"Download failed: {error_msg}")
                return

            # Read torrent file and encode as base64
            try:
                with open(torrent_file, "rb") as f:
                    torrent_data = base64.b64encode(f.read()).decode("utf-8")

                gid = self.app.aria2_manager.aria2_rpc(
                    "aria2.addTorrent", [torrent_data, [], options]
                )
                self.app._log_debug(
                    f"Torrent data encoded, size: {len(torrent_data)} chars"
                )
            except Exception as e:
                error_msg = f"Failed to read torrent file: {e}"
                messagebox.showerror("Error", error_msg)
                self.app._log_debug(f"Download failed: {error_msg}")
                return

        elif metalink_file:
            # Validate metalink file path
            is_valid, error_msg = self.app.file_io_manager.validate_file_path(metalink_file, "metalink file")
            if not is_valid:
                messagebox.showerror("Invalid Metalink File", error_msg)
                self.app._log_warning("Invalid metalink file", path=metalink_file, error=error_msg)
                return
            
            # Check if metalink file exists
            if not os.path.exists(metalink_file):
                error_msg = f"Metalink file not found: {metalink_file}"
                messagebox.showerror("Error", error_msg)
                self.app._log_debug(f"Download failed: {error_msg}")
                return

            # Read metalink file and encode as base64
            try:
                with open(metalink_file, "rb") as f:
                    metalink_data = base64.b64encode(f.read()).decode("utf-8")

                gid = self.app.aria2_manager.aria2_rpc(
                    "aria2.addMetalink", [metalink_data, options]
                )
                self.app._log_debug(f"Added metalink download: {metalink_file}")
            except Exception as e:
                error_msg = f"Failed to read metalink file: {e}"
                messagebox.showerror("Error", error_msg)
                self.app._log_debug(f"Download failed: {error_msg}")
                return
        else:
            # URL download
            url = self.app.url_var.get().strip()
            if not url:
                messagebox.showerror("Error", "Please enter a download URL.")
                return

            # Basic URL validation
            if not (
                url.startswith("http://")
                or url.startswith("https://")
                or url.startswith("ftp://")
                or url.startswith("magnet:")
            ):
                if not messagebox.askyesno(
                    "URL Validation",
                    (
                        f'URL "{url}" does not start with http://, https://, '
                        f'ftp://, or magnet:. Do you want to continue anyway?'
                    ),
                ):
                    return

            # Try to extract filename from URL for conflict checking
            if download_dir and not filename:  # Only if no specific filename was set
                try:
                    from urllib.parse import urlparse, unquote
                    parsed_url = urlparse(url)
                    potential_filename = unquote(os.path.basename(parsed_url.path))
                    
                    # Only check if we got a reasonable filename
                    if potential_filename and '.' in potential_filename and len(potential_filename) < 255:
                        # Check if overwrite mode is enabled
                        overwrite_enabled = hasattr(self.app, "overwrite_var") and self.app.overwrite_var.get()
                        
                        exists, exact_path, similar_files = self.app.file_io_manager.check_file_exists_in_directory(
                            download_dir, potential_filename
                        )
                        
                        if exists and exact_path:
                            if overwrite_enabled:
                                # Overwrite mode is enabled - just log and continue
                                self.app._log_info("URL download may overwrite existing file (overwrite mode enabled)", 
                                                 url=url, potential_filename=potential_filename, existing_path=exact_path)
                            else:
                                # Show warning dialog
                                file_info = self.app.file_io_manager.get_file_info(exact_path)
                                
                                warning_msg = f"A file named '{potential_filename}' already exists in the download directory."
                                if file_info:
                                    warning_msg += f"\n\nExisting file details:"
                                    warning_msg += f"\nSize: {file_info['size_human']}"
                                    warning_msg += f"\nModified: {file_info['modified_human']}"
                                
                                warning_msg += f"\n\nDo you want to continue? aria2c will automatically rename the new file if needed."
                                warning_msg += f"\n\nTip: Enable 'Overwrite existing files without asking' to skip this dialog."
                                
                                if not messagebox.askyesno("File May Already Exist", warning_msg, icon="warning"):
                                    return  # User chose not to continue
                                
                                self.app._log_info("User confirmed URL download despite potential filename conflict", 
                                                 url=url, potential_filename=potential_filename, existing_path=exact_path)
                        
                        elif similar_files:
                            # Just log similar files for URL downloads (less intrusive than named downloads)
                            self.app._log_info("Similar files found for URL download", 
                                             url=url, potential_filename=potential_filename, similar_files=similar_files)
                            
                except Exception as e:
                    # If URL parsing fails, just continue - not critical
                    self.app._log_debug("Could not extract filename from URL for conflict check", url=url, error=str(e))

            try:
                gid = self.app.aria2_manager.aria2_rpc("aria2.addUri", [[url], options])
                if gid:
                    self.app._log_debug(f"Added URL download: {url} with GID: {gid}")
                else:
                    self.app._log_debug(f"aria2.addUri returned None for URL: {url}")
            except Exception as e:
                error_msg = f"Failed to add download: {str(e)}"
                messagebox.showerror("Error", error_msg)
                self.app._log_debug(f"Download RPC error: {error_msg}")
                return

        if not gid:
            error_msg = "Failed to add download. Check URL and try again."
            messagebox.showerror("Error", error_msg)
            self.app._log_debug(f"Download failed: {error_msg}")
            return

        self.app._log_debug(f"Download started with GID: {gid}")
        # Clear URL field after successful add
        if hasattr(self.app, "url_var"):
            self.app.url_var.set("")

        # Force immediate table refresh
        self._refresh_table()

    def pause_selected(self) -> None:
        """Pause selected downloads."""
        if not hasattr(self.app, 'tree') or self.app.tree is None:
            return
        sel = self.app.tree.selection()
        if not sel:
            messagebox.showinfo("Info", "No downloads selected to pause.")
            return

        paused_count = 0
        failed_count = 0
        for iid in sel:
            gid = iid  # In our implementation, the iid is the gid
            try:
                result = self.app.aria2_manager.aria2_rpc("aria2.pause", [gid])
                if result:
                    paused_count += 1
                    self.app._log_debug(f"Paused download: {gid}")
                else:
                    failed_count += 1
                    self.app._log_debug(f"Failed to pause download: {gid}")
            except Exception as e:
                failed_count += 1
                self.app._log_debug(f"Error pausing download {gid}: {e}")
        
        if paused_count > 0:
            message = f"Paused {paused_count} download(s)."
            if failed_count > 0:
                message += f" {failed_count} download(s) could not be paused."
            messagebox.showinfo("Pause Complete", message)
        elif failed_count > 0:
            messagebox.showwarning("Pause Failed", f"Could not pause {failed_count} download(s). They may already be paused or completed.")

    def resume_selected(self) -> None:
        """Resume selected downloads."""
        if not hasattr(self.app, 'tree') or self.app.tree is None:
            return
        sel = self.app.tree.selection()
        if not sel:
            messagebox.showinfo("Info", "No downloads selected to resume.")
            return

        resumed_count = 0
        failed_count = 0
        for iid in sel:
            gid = iid  # In our implementation, the iid is the gid
            try:
                result = self.app.aria2_manager.aria2_rpc("aria2.unpause", [gid])
                if result:
                    resumed_count += 1
                    self.app._log_debug(f"Resumed download: {gid}")
                else:
                    failed_count += 1
                    self.app._log_debug(f"Failed to resume download: {gid}")
            except Exception as e:
                failed_count += 1
                self.app._log_debug(f"Error resuming download {gid}: {e}")
        
        if resumed_count > 0:
            message = f"Resumed {resumed_count} download(s)."
            if failed_count > 0:
                message += f" {failed_count} download(s) could not be resumed."
            messagebox.showinfo("Resume Complete", message)
        elif failed_count > 0:
            messagebox.showwarning("Resume Failed", f"Could not resume {failed_count} download(s). They may already be active or completed.")

    def remove_selected(self) -> None:
        """
        Remove selected downloads - FORCEFULLY stops and removes downloads.
        
        This method will:
        - Immediately STOP active downloads that are currently running
        - Remove downloads from aria2's active queue  
        - Work on downloads in any state (active, waiting, completed, stopped)
        
        Use this when you want to CANCEL/ABORT downloads in progress.
        WARNING: This will interrupt and stop active downloads.
        """
        if not hasattr(self.app, 'tree') or self.app.tree is None:
            return
        sel = self.app.tree.selection()
        if not sel:
            messagebox.showinfo("Info", "No downloads selected to remove.")
            return

        # Ask for confirmation
        count = len(sel)
        if not messagebox.askyesno(
            "Confirm Remove",
            f"Remove {count} selected download(s)?\n\n"
            f"This will stop and remove them from aria2.",
        ):
            return

        removed_count = 0
        failed_count = 0
        for iid in sel:
            gid = iid  # In our implementation, the iid is the gid
            try:
                # First try to remove active/waiting downloads
                result = self.app.aria2_manager.aria2_rpc("aria2.remove", [gid])
                if result:
                    self.downloads.pop(gid, None)
                    self._completed_gids.discard(gid)
                    removed_count += 1
                    self.app._log_debug(f"Removed active download: {gid}")
                else:
                    # If remove failed, try to remove from download results (for completed/stopped downloads)
                    result = self.app.aria2_manager.aria2_rpc("aria2.removeDownloadResult", [gid])
                    if result:
                        self.downloads.pop(gid, None)
                        self._completed_gids.discard(gid)
                        removed_count += 1
                        self.app._log_debug(f"Removed completed download: {gid}")
                    else:
                        failed_count += 1
                        self.app._log_debug(f"Failed to remove download: {gid}")
            except Exception as e:
                failed_count += 1
                self.app._log_debug(f"Error removing download {gid}: {e}")

        self._refresh_table()
        
        if removed_count > 0:
            message = f"Removed {removed_count} download(s)."
            if failed_count > 0:
                message += f" {failed_count} download(s) could not be removed."
            messagebox.showinfo("Remove Complete", message)
        elif failed_count > 0:
            messagebox.showwarning("Remove Failed", f"Could not remove {failed_count} download(s). They may already be completed or removed.")

    def clear_selected(self) -> None:
        """
        Clear selected downloads - GENTLY removes downloads from the list.
        
        This method will:
        - Only remove COMPLETED or STOPPED downloads from the history
        - NOT interrupt active downloads
        - Clean up the download list for better organization
        
        Use this for housekeeping and organizing your download history.
        Safe to use - won't affect ongoing downloads.
        """
        if not hasattr(self.app, 'tree') or self.app.tree is None:
            return
        sel = self.app.tree.selection()
        if not sel:
            messagebox.showinfo("Info", "No downloads selected to clear.")
            return

        # Ask for confirmation
        count = len(sel)
        if not messagebox.askyesno(
            "Confirm Clear",
            f"Clear {count} selected download(s) from aria2?\n\n"
            f"This will remove them from aria2's download list.",
        ):
            return

        cleared_count = 0
        for iid in sel:
            gid = iid  # In our implementation, the iid is the gid
            try:
                # Try to remove from aria2 first
                self.app.aria2_manager.aria2_rpc("aria2.removeDownloadResult", [gid])

                # Remove from local tracking
                self.downloads.pop(gid, None)
                self._completed_gids.discard(gid)

                cleared_count += 1
                self.app._log_debug(f"Cleared download: {gid}")
            except Exception as e:
                self.app._log_debug(f"Failed to clear download {gid}: {e}")

        self._refresh_table()
        if cleared_count > 0:
            messagebox.showinfo(
                "Clear Complete", f"Cleared {cleared_count} download(s)."
            )
        else:
            messagebox.showwarning("Clear Failed", "No downloads were cleared.")

    def _cleanup_memory(self) -> None:
        """
        Clean up memory by limiting download history and clearing old data.

        This method is called periodically to manage memory usage.
        """
        # Limit completed downloads history
        if len(self._completed_gids) > MAX_DOWNLOAD_HISTORY:
            self._completed_gids = set(
                list(self._completed_gids)[-MAX_DOWNLOAD_HISTORY:]
            )

        # Clear old downloads that are no longer tracked
        current_time = time.time()
        old_gids = []
        for gid in self.downloads:
            if gid not in self._completed_gids:
                # Keep only recent downloads (older than 1 hour)
                if current_time - self._last_update_time > 3600:
                    old_gids.append(gid)

        for gid in old_gids:
            self.downloads.pop(gid, None)
    def _validate_url(self, url: str) -> bool:
        """
        Validate URL format and security.
        
        Args:
            url: URL to validate
            
        Returns:
            bool: True if URL is valid and safe
        """
        try:
            import urllib.parse
            
            # Basic length check
            if len(url) > 2048:  # Reasonable URL length limit
                return False
            
            # Parse URL
            parsed = urllib.parse.urlparse(url)
            
            # Check scheme
            allowed_schemes = {'http', 'https', 'ftp', 'ftps', 'magnet', 'sftp'}
            if parsed.scheme.lower() not in allowed_schemes:
                if parsed.scheme.lower() == 'magnet' or url.startswith('magnet:'):
                    return True  # Allow magnet links
                return False
            
            # For magnet links, no further validation needed
            if parsed.scheme.lower() == 'magnet' or url.startswith('magnet:'):
                return True
            
            # Check hostname for regular URLs
            if not parsed.hostname and not url.startswith('magnet:'):
                return False
            
            # Prevent local/private network access for security
            hostname = parsed.hostname.lower() if parsed.hostname else ''
            
            # Block localhost and private IPs
            blocked_hosts = {
                'localhost', '127.0.0.1', '::1',
                '0.0.0.0'
            }
            
            if any(hostname.startswith(blocked) for blocked in blocked_hosts):
                return False
            
            # Block file:// and other dangerous schemes
            if parsed.scheme.lower() in {'file', 'javascript', 'data'}:
                return False
            
            # Basic format validation
            if not parsed.netloc:
                return False
                
            return True
            
        except Exception:
            return False

    def _cleanup_memory(self) -> None:
        """Clean up memory by removing old entries and forcing garbage collection."""
        try:
            with self._downloads_lock:
                # Limit downloads dictionary size
                if len(self.downloads) > MAX_DOWNLOAD_HISTORY * 2:
                    # Keep only the most recent entries
                    sorted_downloads = sorted(
                        self.downloads.items(),
                        key=lambda x: x[1].get('status', ''),
                        reverse=True
                    )
                    self.downloads = dict(sorted_downloads[:MAX_DOWNLOAD_HISTORY])
                
                # Limit completed GIDs set
                if len(self._completed_gids) > MAX_DOWNLOAD_HISTORY:
                    # Convert to list, sort, and keep only recent ones
                    completed_list = list(self._completed_gids)
                    self._completed_gids = set(completed_list[-MAX_DOWNLOAD_HISTORY:])
            
            # Force garbage collection
            import gc
            gc.collect()
            
        except Exception as e:
            if self.error_handler:
                self.error_handler.handle_error(
                    e, "memory cleanup", "download_manager", ErrorSeverity.LOW
                )
    def show_error_message(self, gid: str) -> None:
        """
        Show a dialog with the error message for a failed download.
        Args:
            gid: The GID of the failed download.
        """
        try:
            download_info = self.app.aria2_manager.aria2_rpc(
                "aria2.tellStatus", [gid, ["errorMessage"]]
            )
            if download_info and "errorMessage" in download_info:
                error_message = download_info["errorMessage"]
                messagebox.showerror(f"Download Error (GID: {gid})", error_message)
        except Exception as e:
            self.app._log_debug(f"Error getting error message for GID {gid}: {e}")