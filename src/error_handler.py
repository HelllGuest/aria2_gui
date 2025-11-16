"""
Centralized Error Handler Module - Provides error handling with recovery strategies.

This module provides centralized error handling for the Advanced Aria2 GUI application,
including specific error handling for network, file, and process errors with recovery
strategies and user notification callbacks.
"""

from __future__ import annotations

import time
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Union
from dataclasses import dataclass
import requests
import psutil

try:
    from .logging_manager import LoggingManager
except ImportError:
    from logging_manager import LoggingManager


class ErrorSeverity(Enum):
    """Error severity levels for categorizing errors."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ErrorCategory(Enum):
    """Error categories for different types of errors."""
    NETWORK = "network"
    FILE_IO = "file_io"
    PROCESS = "process"
    CONFIGURATION = "configuration"
    RPC = "rpc"
    GUI = "gui"
    UNKNOWN = "unknown"


@dataclass
class ErrorContext:
    """Context information for error handling."""
    operation: str
    component: str
    error_type: str
    severity: ErrorSeverity
    category: ErrorCategory
    timestamp: float
    retry_count: int = 0
    max_retries: int = 3
    user_data: Optional[Dict[str, Any]] = None


class RecoveryStrategy:
    """Base class for error recovery strategies."""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
    
    def can_recover(self, context: ErrorContext, error: Exception) -> bool:
        """
        Check if this strategy can recover from the given error.
        
        Args:
            context: Error context information
            error: The exception that occurred
            
        Returns:
            bool: True if recovery is possible
        """
        return False
    
    def recover(self, context: ErrorContext, error: Exception) -> bool:
        """
        Attempt to recover from the error.
        
        Args:
            context: Error context information
            error: The exception that occurred
            
        Returns:
            bool: True if recovery was successful
        """
        return False


class RetryStrategy(RecoveryStrategy):
    """Recovery strategy that retries the operation with exponential backoff."""
    
    def __init__(self, max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 30.0):
        super().__init__("retry", "Retry operation with exponential backoff")
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
    
    def can_recover(self, context: ErrorContext, error: Exception) -> bool:
        """Check if retry is appropriate for this error."""
        # Retry for network errors, temporary file errors, and RPC errors
        if context.category in [ErrorCategory.NETWORK, ErrorCategory.RPC]:
            return context.retry_count < self.max_retries
        
        # Retry for specific file I/O errors
        if context.category == ErrorCategory.FILE_IO:
            if isinstance(error, (PermissionError, OSError)) and context.retry_count < 2:
                return True
        
        return False
    
    def recover(self, context: ErrorContext, error: Exception) -> bool:
        """Attempt recovery by waiting and retrying."""
        if not self.can_recover(context, error):
            return False
        
        # Calculate delay with exponential backoff
        delay = min(self.base_delay * (2 ** context.retry_count), self.max_delay)
        time.sleep(delay)
        
        return True


class FallbackStrategy(RecoveryStrategy):
    """Recovery strategy that uses fallback options."""
    
    def __init__(self):
        super().__init__("fallback", "Use fallback options when primary fails")
    
    def can_recover(self, context: ErrorContext, error: Exception) -> bool:
        """Check if fallback is available for this error."""
        # Fallback available for file operations and configuration
        return context.category in [ErrorCategory.FILE_IO, ErrorCategory.CONFIGURATION]
    
    def recover(self, context: ErrorContext, error: Exception) -> bool:
        """Attempt recovery using fallback options."""
        try:
            if context.category == ErrorCategory.FILE_IO:
                return self._recover_file_io(context, error)
            elif context.category == ErrorCategory.CONFIGURATION:
                return self._recover_configuration(context, error)
            return False
        except Exception as recovery_error:
            # Recovery itself failed
            return False
    
    def _recover_file_io(self, context: ErrorContext, error: Exception) -> bool:
        """Recover from file I/O errors using fallback paths."""
        try:
            # For file operations, try alternative paths
            if isinstance(error, PermissionError):
                # Try using temp directory as fallback
                import tempfile
                import os
                
                if context.user_data and 'file_path' in context.user_data:
                    original_path = context.user_data['file_path']
                    filename = os.path.basename(original_path)
                    fallback_path = os.path.join(tempfile.gettempdir(), filename)
                    context.user_data['fallback_path'] = fallback_path
                    return True
                    
            elif isinstance(error, FileNotFoundError):
                # For missing files, check common alternative locations
                if context.user_data and 'file_path' in context.user_data:
                    original_path = context.user_data['file_path']
                    # Try common alternative locations
                    alternatives = [
                        os.path.join(os.path.expanduser("~"), os.path.basename(original_path)),
                        os.path.join(tempfile.gettempdir(), os.path.basename(original_path))
                    ]
                    
                    for alt_path in alternatives:
                        if os.path.exists(alt_path):
                            context.user_data['fallback_path'] = alt_path
                            return True
            
            return False
        except Exception:
            return False
    
    def _recover_configuration(self, context: ErrorContext, error: Exception) -> bool:
        """Recover from configuration errors using default values."""
        try:
            # For configuration errors, use safe defaults
            if isinstance(error, (KeyError, ValueError)):
                # Set safe default values
                context.user_data = context.user_data or {}
                context.user_data['use_defaults'] = True
                return True
            return False
        except Exception:
            return False


class GracefulDegradationStrategy(RecoveryStrategy):
    """Recovery strategy that continues with reduced functionality."""
    
    def __init__(self):
        super().__init__("graceful_degradation", "Continue with reduced functionality")
    
    def can_recover(self, context: ErrorContext, error: Exception) -> bool:
        """Check if graceful degradation is possible."""
        # Allow degradation for non-critical operations
        return context.severity in [ErrorSeverity.LOW, ErrorSeverity.MEDIUM]
    
    def recover(self, context: ErrorContext, error: Exception) -> bool:
        """Attempt recovery by continuing with reduced functionality."""
        return True


class ErrorHandler:
    """Centralized error handler with recovery strategies and user notifications."""
    
    def __init__(self, logger: LoggingManager, user_callback: Optional[Callable[[str, str], None]] = None):
        """
        Initialize error handler.
        
        Args:
            logger: Logging manager instance
            user_callback: Optional callback for user notifications (title, message)
        """
        self.logger = logger
        self.user_callback = user_callback
        self.error_history: List[ErrorContext] = []
        self.max_history = 100
        
        # Initialize recovery strategies
        self.strategies = [
            RetryStrategy(),
            FallbackStrategy(),
            GracefulDegradationStrategy()
        ]
        
        # Error type mappings
        self.error_categories = {
            requests.RequestException: ErrorCategory.NETWORK,
            requests.ConnectionError: ErrorCategory.NETWORK,
            requests.Timeout: ErrorCategory.NETWORK,
            requests.HTTPError: ErrorCategory.NETWORK,
            PermissionError: ErrorCategory.FILE_IO,
            FileNotFoundError: ErrorCategory.FILE_IO,
            OSError: ErrorCategory.FILE_IO,
            IOError: ErrorCategory.FILE_IO,
            psutil.NoSuchProcess: ErrorCategory.PROCESS,
            psutil.AccessDenied: ErrorCategory.PROCESS,

            ValueError: ErrorCategory.CONFIGURATION,
            KeyError: ErrorCategory.CONFIGURATION,
            AttributeError: ErrorCategory.GUI,
            TypeError: ErrorCategory.CONFIGURATION,
        }
    
    def handle_error(
        self,
        error: Exception,
        operation: str,
        component: str,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        user_data: Optional[Dict[str, Any]] = None,
        retry_callback: Optional[Callable[[], Any]] = None
    ) -> Optional[Any]:
        """
        Handle an error with appropriate recovery strategies.
        
        Args:
            error: The exception that occurred
            operation: Description of the operation that failed
            component: Component where the error occurred
            severity: Error severity level
            user_data: Additional context data
            retry_callback: Optional callback to retry the operation
            
        Returns:
            Optional[Any]: Result of recovery attempt or None if failed
        """
        # Determine error category
        category = self._categorize_error(error)
        
        # Create error context
        context = ErrorContext(
            operation=operation,
            component=component,
            error_type=type(error).__name__,
            severity=severity,
            category=category,
            timestamp=time.time(),
            user_data=user_data or {}
        )
        
        # Log the error
        self._log_error(context, error)
        
        # Add to history
        self._add_to_history(context)
        
        # Attempt recovery
        recovery_result = self._attempt_recovery(context, error, retry_callback)
        
        # Notify user if needed
        self._notify_user_if_needed(context, error, recovery_result)
        
        return recovery_result
    
    def handle_network_error(
        self,
        error: Union[requests.RequestException, Exception],
        operation: str,
        url: Optional[str] = None,
        retry_callback: Optional[Callable[[], Any]] = None
    ) -> Optional[Any]:
        """
        Handle network-specific errors with appropriate recovery.
        
        Args:
            error: Network error that occurred
            operation: Description of the network operation
            url: Optional URL that failed
            retry_callback: Optional callback to retry the operation
            
        Returns:
            Optional[Any]: Result of recovery attempt or None if failed
        """
        user_data = {"url": url} if url else None
        
        # Determine severity based on error type
        if isinstance(error, requests.Timeout):
            severity = ErrorSeverity.MEDIUM
        elif isinstance(error, requests.ConnectionError):
            severity = ErrorSeverity.HIGH
        elif isinstance(error, requests.HTTPError):
            if hasattr(error, 'response') and error.response:
                status_code = error.response.status_code
                severity = ErrorSeverity.HIGH if status_code >= 500 else ErrorSeverity.MEDIUM
            else:
                severity = ErrorSeverity.MEDIUM
        else:
            severity = ErrorSeverity.MEDIUM
        
        return self.handle_error(
            error=error,
            operation=operation,
            component="network",
            severity=severity,
            user_data=user_data,
            retry_callback=retry_callback
        )
    
    def handle_file_error(
        self,
        error: Exception,
        operation: str,
        file_path: Optional[str] = None,
        retry_callback: Optional[Callable[[], Any]] = None
    ) -> Optional[Any]:
        """
        Handle file I/O errors with appropriate recovery.
        
        Args:
            error: File I/O error that occurred
            operation: Description of the file operation
            file_path: Optional file path that failed
            retry_callback: Optional callback to retry the operation
            
        Returns:
            Optional[Any]: Result of recovery attempt or None if failed
        """
        user_data = {"file_path": file_path} if file_path else None
        
        # Determine severity based on error type
        if isinstance(error, PermissionError):
            severity = ErrorSeverity.HIGH
        elif isinstance(error, FileNotFoundError):
            severity = ErrorSeverity.MEDIUM
        elif isinstance(error, OSError):
            severity = ErrorSeverity.HIGH
        else:
            severity = ErrorSeverity.MEDIUM
        
        return self.handle_error(
            error=error,
            operation=operation,
            component="file_io",
            severity=severity,
            user_data=user_data,
            retry_callback=retry_callback
        )
    
    def handle_process_error(
        self,
        error: Exception,
        operation: str,
        process_name: Optional[str] = None,
        retry_callback: Optional[Callable[[], Any]] = None
    ) -> Optional[Any]:
        """
        Handle process management errors with appropriate recovery.
        
        Args:
            error: Process error that occurred
            operation: Description of the process operation
            process_name: Optional process name that failed
            retry_callback: Optional callback to retry the operation
            
        Returns:
            Optional[Any]: Result of recovery attempt or None if failed
        """
        user_data = {"process_name": process_name} if process_name else None
        
        # Determine severity based on error type
        if isinstance(error, psutil.AccessDenied):
            severity = ErrorSeverity.HIGH
        elif isinstance(error, psutil.NoSuchProcess):
            severity = ErrorSeverity.LOW  # Process might have already terminated
        else:
            severity = ErrorSeverity.MEDIUM
        
        return self.handle_error(
            error=error,
            operation=operation,
            component="process",
            severity=severity,
            user_data=user_data,
            retry_callback=retry_callback
        )
    
    def handle_rpc_error(
        self,
        error: Exception,
        operation: str,
        method: Optional[str] = None,
        retry_callback: Optional[Callable[[], Any]] = None
    ) -> Optional[Any]:
        """
        Handle RPC communication errors with appropriate recovery.
        
        Args:
            error: RPC error that occurred
            operation: Description of the RPC operation
            method: Optional RPC method that failed
            retry_callback: Optional callback to retry the operation
            
        Returns:
            Optional[Any]: Result of recovery attempt or None if failed
        """
        user_data = {"rpc_method": method} if method else None
        
        # RPC errors are generally medium severity unless it's a connection issue
        if isinstance(error, requests.ConnectionError):
            severity = ErrorSeverity.HIGH
        else:
            severity = ErrorSeverity.MEDIUM
        
        return self.handle_error(
            error=error,
            operation=operation,
            component="rpc",
            severity=severity,
            user_data=user_data,
            retry_callback=retry_callback
        )
    
    def get_error_statistics(self) -> Dict[str, Any]:
        """
        Get error statistics from the error history.
        
        Returns:
            Dict[str, Any]: Error statistics including counts by category and severity
        """
        if not self.error_history:
            return {"total_errors": 0}
        
        stats = {
            "total_errors": len(self.error_history),
            "by_category": {},
            "by_severity": {},
            "by_component": {},
            "recent_errors": 0  # Errors in last hour
        }
        
        current_time = time.time()
        one_hour_ago = current_time - 3600
        
        for context in self.error_history:
            # Count by category
            category = context.category.value
            stats["by_category"][category] = stats["by_category"].get(category, 0) + 1
            
            # Count by severity
            severity = context.severity.value
            stats["by_severity"][severity] = stats["by_severity"].get(severity, 0) + 1
            
            # Count by component
            component = context.component
            stats["by_component"][component] = stats["by_component"].get(component, 0) + 1
            
            # Count recent errors
            if context.timestamp > one_hour_ago:
                stats["recent_errors"] += 1
        
        return stats
    
    def clear_error_history(self) -> None:
        """Clear the error history."""
        self.error_history.clear()
        self.logger.info("Error history cleared")
    
    def _categorize_error(self, error: Exception) -> ErrorCategory:
        """Categorize an error based on its type."""
        error_type = type(error)
        
        # Check direct type mapping
        if error_type in self.error_categories:
            return self.error_categories[error_type]
        
        # Check inheritance
        for exc_type, category in self.error_categories.items():
            if isinstance(error, exc_type):
                return category
        
        return ErrorCategory.UNKNOWN
    
    def _attempt_recovery(
        self,
        context: ErrorContext,
        error: Exception,
        retry_callback: Optional[Callable[[], Any]]
    ) -> Optional[Any]:
        """Attempt recovery using available strategies."""
        for strategy in self.strategies:
            if strategy.can_recover(context, error):
                self.logger.debug(
                    f"Attempting recovery with strategy: {strategy.name}",
                    operation=context.operation,
                    component=context.component,
                    strategy=strategy.name
                )
                
                try:
                    if strategy.recover(context, error):
                        # If retry strategy and callback provided, attempt retry
                        if isinstance(strategy, RetryStrategy) and retry_callback:
                            context.retry_count += 1
                            try:
                                result = retry_callback()
                                self.logger.info(
                                    f"Recovery successful with strategy: {strategy.name}",
                                    operation=context.operation,
                                    component=context.component,
                                    retry_count=context.retry_count
                                )
                                return result
                            except Exception as retry_error:
                                # Recursive call for retry error
                                return self.handle_error(
                                    retry_error,
                                    context.operation,
                                    context.component,
                                    context.severity,
                                    context.user_data,
                                    retry_callback
                                )
                        else:
                            self.logger.info(
                                f"Recovery strategy applied: {strategy.name}",
                                operation=context.operation,
                                component=context.component
                            )
                            return True
                except Exception as recovery_error:
                    self.logger.warning(
                        f"Recovery strategy failed: {strategy.name}",
                        operation=context.operation,
                        component=context.component,
                        error=str(recovery_error)
                    )
        
        return None
    
    def _log_error(self, context: ErrorContext, error: Exception) -> None:
        """Log the error with appropriate level and context."""
        log_context = {
            "operation": context.operation,
            "component": context.component,
            "error_type": context.error_type,
            "category": context.category.value,
            "severity": context.severity.value
        }
        
        if context.user_data:
            log_context.update(context.user_data)
        
        # Log at appropriate level based on severity
        if context.severity == ErrorSeverity.CRITICAL:
            self.logger.log_error(error, context.operation, log_context)
        elif context.severity == ErrorSeverity.HIGH:
            self.logger.error(f"High severity error in {context.operation}: {str(error)}", **log_context)
        elif context.severity == ErrorSeverity.MEDIUM:
            self.logger.warning(f"Error in {context.operation}: {str(error)}", **log_context)
        else:
            self.logger.debug(f"Minor error in {context.operation}: {str(error)}", **log_context)
    
    def _notify_user_if_needed(self, context: ErrorContext, error: Exception, recovery_result: Optional[Any]) -> None:
        """Notify user if the error severity warrants it."""
        if not self.user_callback:
            return
        
        # Notify for high and critical errors, or if recovery failed
        should_notify = (
            context.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL] or
            (context.severity == ErrorSeverity.MEDIUM and recovery_result is None)
        )
        
        if should_notify:
            title = f"{context.component.title()} Error"
            
            if recovery_result is not None:
                message = f"An error occurred during {context.operation}, but recovery was successful.\n\nError: {str(error)}"
            else:
                message = f"An error occurred during {context.operation}.\n\nError: {str(error)}\n\nPlease check the logs for more details."
            
            try:
                self.user_callback(title, message)
            except Exception as callback_error:
                self.logger.warning(
                    "Failed to notify user of error",
                    callback_error=str(callback_error),
                    original_error=str(error)
                )
    
    def _add_to_history(self, context: ErrorContext) -> None:
        """Add error context to history with size limit."""
        self.error_history.append(context)
        
        # Limit history size
        if len(self.error_history) > self.max_history:
            self.error_history = self.error_history[-self.max_history:]