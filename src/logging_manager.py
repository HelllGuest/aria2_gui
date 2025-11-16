"""
Centralized logging system for Advanced Aria2 GUI.

This module provides structured logging with GUI integration and file output support.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
import threading
import tkinter as tk
from typing import Any, Dict, Optional
from tkinter import scrolledtext

try:
    from .config import ConfigManager
except ImportError:
    from config import ConfigManager


class GUILogHandler(logging.Handler):
    """Custom logging handler that writes to GUI console widget."""
    
    def __init__(self, console_widget: scrolledtext.ScrolledText, max_lines: int = 1000):
        """
        Initialize GUI log handler.
        
        Args:
            console_widget: ScrolledText widget for log output
            max_lines: Maximum number of lines to keep in console
        """
        super().__init__()
        self.console_widget = console_widget
        self.max_lines = max_lines
        self._lock = threading.Lock()
        
        # Set up formatter for GUI output
        formatter = logging.Formatter(
            fmt='[%(asctime)s] %(levelname)s - %(message)s',
            datefmt='%H:%M:%S'
        )
        self.setFormatter(formatter)
    
    def emit(self, record: logging.LogRecord) -> None:
        """
        Emit log record to GUI console.
        
        Args:
            record: Log record to emit
        """
        try:
            with self._lock:
                # Format the message
                msg = self.format(record)
                
                # Schedule GUI update in main thread
                self.console_widget.after_idle(self._update_console, msg)
                
        except Exception as e:
            # Avoid logging loops by using print for critical logging errors
            print(f"Critical logging error in emit: {e}", file=sys.stderr)
    
    def _update_console(self, message: str) -> None:
        """
        Update console widget with new message.
        
        Args:
            message: Formatted log message
        """
        try:
            # Enable editing temporarily
            self.console_widget.config(state=tk.NORMAL)
            
            # Add new message
            self.console_widget.insert(tk.END, f"{message}\n")
            
            # Limit number of lines
            content = self.console_widget.get("1.0", tk.END)
            lines = content.split("\n")
            if len(lines) > self.max_lines:
                # Keep only the last max_lines
                new_content = "\n".join(lines[-self.max_lines:])
                self.console_widget.delete("1.0", tk.END)
                self.console_widget.insert("1.0", new_content)
            
            # Auto-scroll to bottom
            self.console_widget.see(tk.END)
            
            # Disable editing
            self.console_widget.config(state=tk.DISABLED)
            
        except Exception as e:
            # Avoid logging loops by using print for GUI logging errors
            print(f"GUI logging error in emit: {e}", file=sys.stderr)


class LoggingManager:
    """Centralized logging with GUI and file output support."""
    
    def __init__(self, config: ConfigManager, gui_handler: Optional[GUILogHandler] = None):
        """
        Initialize logging manager.
        
        Args:
            config: Configuration manager instance
            gui_handler: Optional GUI log handler
        """
        self.config = config
        self.gui_handler = gui_handler
        self.file_handler: Optional[logging.FileHandler] = None
        self.logger = logging.getLogger("aria2_gui")
        self._setup_complete = False
        
        # Set up logging
        self.setup_logging()
    
    def setup_logging(self) -> None:
        """Configure logging handlers and formatters."""
        if self._setup_complete:
            return
        
        app_config = self.config.load_config()
        
        # Clear any existing handlers
        self.logger.handlers.clear()
        
        # Set log level
        level_map = {
            "debug": logging.DEBUG,
            "info": logging.INFO,
            "warn": logging.WARNING,
            "error": logging.ERROR
        }
        log_level = level_map.get(app_config.log_level, logging.INFO)
        self.logger.setLevel(log_level)
        
        # Console handler (always present for terminal output)
        console_handler = logging.StreamHandler()
        console_formatter = logging.Formatter(
            fmt='[%(asctime)s] %(name)s - %(levelname)s - %(message)s',
            datefmt='%H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
        
        # GUI handler (if provided)
        if self.gui_handler:
            self.logger.addHandler(self.gui_handler)
        
        # File handler (if configured)
        if app_config.log_file:
            try:
                # Ensure log directory exists
                log_dir = os.path.dirname(app_config.log_file)
                if log_dir and not os.path.exists(log_dir):
                    os.makedirs(log_dir, exist_ok=True)
                
                # Create rotating file handler
                self.file_handler = logging.handlers.RotatingFileHandler(
                    app_config.log_file,
                    maxBytes=10 * 1024 * 1024,  # 10MB
                    backupCount=5
                )
                
                file_formatter = logging.Formatter(
                    fmt='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S'
                )
                self.file_handler.setFormatter(file_formatter)
                self.logger.addHandler(self.file_handler)
                
                self.logger.info(f"File logging enabled: {app_config.log_file}")
                
            except Exception as e:
                # Log to console if file logging fails
                self.logger.error(f"Failed to set up file logging: {e}")
        
        self._setup_complete = True
        self.logger.info("Logging system initialized")
    
    def log_operation(self, operation: str, context: Optional[Dict[str, Any]] = None, level: str = "info") -> None:
        """
        Log structured operation with context.
        
        Args:
            operation: Operation description
            context: Additional context information
            level: Log level (debug, info, warn, error)
        """
        context = context or {}
        
        # Build message with context
        message_parts = [operation]
        if context:
            context_str = ", ".join(f"{k}={v}" for k, v in context.items())
            message_parts.append(f"({context_str})")
        
        message = " ".join(message_parts)
        
        # Log at appropriate level
        level_map = {
            "debug": self.logger.debug,
            "info": self.logger.info,
            "warn": self.logger.warning,
            "error": self.logger.error
        }
        
        log_func = level_map.get(level, self.logger.info)
        log_func(message)
    
    def log_error(self, error: Exception, operation: str, context: Optional[Dict[str, Any]] = None) -> None:
        """
        Log error with full context and stack trace.
        
        Args:
            error: Exception that occurred
            operation: Operation that failed
            context: Additional context information
        """
        context = context or {}
        context["error_type"] = type(error).__name__
        
        message_parts = [f"Operation failed: {operation}"]
        if context:
            context_str = ", ".join(f"{k}={v}" for k, v in context.items())
            message_parts.append(f"({context_str})")
        
        message = " ".join(message_parts)
        
        # Log with exception info
        self.logger.error(message, exc_info=True)
    
    def debug(self, message: str, **kwargs) -> None:
        """Log debug message with optional context."""
        self.log_operation(message, kwargs, "debug")
    
    def info(self, message: str, **kwargs) -> None:
        """Log info message with optional context."""
        self.log_operation(message, kwargs, "info")
    
    def warning(self, message: str, **kwargs) -> None:
        """Log warning message with optional context."""
        self.log_operation(message, kwargs, "warn")
    
    def error(self, message: str, **kwargs) -> None:
        """Log error message with optional context."""
        self.log_operation(message, kwargs, "error")
    
    def set_gui_handler(self, gui_handler: GUILogHandler) -> None:
        """
        Set or update GUI handler.
        
        Args:
            gui_handler: GUI log handler to add
        """
        # Remove existing GUI handler if present
        if self.gui_handler:
            self.logger.removeHandler(self.gui_handler)
        
        # Add new handler
        self.gui_handler = gui_handler
        self.logger.addHandler(gui_handler)
        
        self.logger.info("GUI log handler updated")
    
    def get_log_level(self) -> str:
        """Get current log level as string."""
        level_map = {
            logging.DEBUG: "debug",
            logging.INFO: "info",
            logging.WARNING: "warn",
            logging.ERROR: "error"
        }
        return level_map.get(self.logger.level, "info")
    
    def set_log_level(self, level: str) -> None:
        """
        Set log level.
        
        Args:
            level: Log level (debug, info, warn, error)
        """
        level_map = {
            "debug": logging.DEBUG,
            "info": logging.INFO,
            "warn": logging.WARNING,
            "error": logging.ERROR
        }
        
        if level in level_map:
            self.logger.setLevel(level_map[level])
            self.logger.info(f"Log level changed to: {level}")
        else:
            self.logger.warning(f"Invalid log level: {level}")