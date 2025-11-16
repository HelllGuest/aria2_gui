"""
Robust file I/O operations with error handling and fallbacks.

This module provides safe file operations with comprehensive error handling,
fallback mechanisms, and clear error messages for the Advanced Aria2 GUI.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from .logging_manager import LoggingManager
    from .utils import format_file_size
except ImportError:
    from logging_manager import LoggingManager
    from utils import format_file_size


class FileIOManager:
    """Handles file operations with robust error handling and fallbacks."""
    
    def __init__(self, logger: LoggingManager):
        """
        Initialize file I/O manager.
        
        Args:
            logger: Logging manager instance
        """
        self.logger = logger
    
    def create_directory_safe(self, path: str, fallback_paths: Optional[List[str]] = None) -> str:
        """
        Create directory with fallback options and proper error handling.
        
        Args:
            path: Primary directory path to create
            fallback_paths: List of fallback paths to try if primary fails
            
        Returns:
            str: Path to successfully created directory
            
        Raises:
            OSError: If all directory creation attempts fail
        """
        fallback_paths = fallback_paths or []
        all_paths = [path] + fallback_paths
        
        for attempt_path in all_paths:
            try:
                # Expand user path and resolve
                resolved_path = os.path.abspath(os.path.expanduser(attempt_path))
                
                # Create directory if it doesn't exist
                os.makedirs(resolved_path, exist_ok=True)
                
                # Verify directory is writable
                if self._is_directory_writable(resolved_path):
                    self.logger.debug(
                        "Directory created successfully",
                        path=resolved_path,
                        was_fallback=(attempt_path != path)
                    )
                    return resolved_path
                else:
                    raise PermissionError(f"Directory is not writable: {resolved_path}")
                    
            except PermissionError as e:
                self.logger.warning(
                    "Permission denied creating directory",
                    path=attempt_path,
                    error=str(e)
                )
                continue
                
            except OSError as e:
                self.logger.warning(
                    "OS error creating directory",
                    path=attempt_path,
                    error=str(e)
                )
                continue
                
            except Exception as e:
                self.logger.warning(
                    "Unexpected error creating directory",
                    path=attempt_path,
                    error=str(e)
                )
                continue
        
        # All attempts failed
        error_msg = f"Failed to create directory at any of the attempted paths: {all_paths}"
        self.logger.error(error_msg)
        raise OSError(error_msg)
    
    def validate_file_path(self, path: str, operation: str) -> Tuple[bool, str]:
        """
        Validate file path and return success status with error message.
        Enhanced security validation to prevent path traversal attacks.
        
        Args:
            path: File path to validate
            operation: Description of the operation (for error messages)
            
        Returns:
            Tuple[bool, str]: (is_valid, error_message)
        """
        if not path or not path.strip():
            return False, f"Empty path provided for {operation}"
        
        try:
            original_path = path.strip()
            
            # Security check: detect path traversal attempts
            if '..' in original_path or '~' in original_path:
                # Allow ~ for home directory expansion but validate carefully
                if original_path.startswith('~'):
                    # Only allow simple home directory expansion
                    if not original_path.startswith('~/') and original_path != '~':
                        return False, f"Invalid home directory path for {operation}: {original_path}"
                elif '..' in original_path:
                    return False, f"Path traversal detected in path for {operation}: {original_path}"
            
            # Expand and resolve path
            resolved_path = os.path.abspath(os.path.expanduser(original_path))
            
            # Security check: ensure resolved path doesn't escape expected boundaries
            # Get the application's base directory as a security boundary
            app_base = os.path.abspath(os.path.dirname(__file__))
            user_home = os.path.abspath(os.path.expanduser("~"))
            temp_dir = os.path.abspath(tempfile.gettempdir())
            
            # Allow paths within user home, temp directory, or application directory
            allowed_prefixes = [user_home, temp_dir, app_base]
            
            # For system-wide operations, also allow common system paths
            if operation in ["log file", "config file"]:
                if os.name == 'nt':
                    # Windows system paths
                    allowed_prefixes.extend([
                        os.path.abspath("C:\\ProgramData"),
                        os.path.abspath("C:\\Users")
                    ])
                else:
                    # Unix system paths
                    allowed_prefixes.extend([
                        "/var/log",
                        "/tmp",
                        "/opt"
                    ])
            
            # Check if resolved path is within allowed boundaries
            path_allowed = any(resolved_path.startswith(prefix) for prefix in allowed_prefixes)
            if not path_allowed:
                return False, f"Path outside allowed directories for {operation}: {resolved_path}"
            
            # Check if path is too long (Windows limitation)
            if len(resolved_path) > 260 and os.name == 'nt':
                return False, f"Path too long for {operation} (Windows limit: 260 characters): {resolved_path}"
            
            # Check for invalid characters
            if os.name == 'nt':
                # On Windows, check for invalid characters
                invalid_chars = '<>"|?*'
                # Check for colon not in drive position (position 1)
                colon_positions = [i for i, char in enumerate(resolved_path) if char == ':']
                invalid_colon = any(pos != 1 for pos in colon_positions)
                if any(char in resolved_path for char in invalid_chars) or invalid_colon:
                    return False, f"Invalid characters in path for {operation}: {resolved_path}"
            else:
                # On Unix-like systems, check for null character and other problematic chars
                invalid_chars = ['\0', '\r', '\n']
                if any(char in resolved_path for char in invalid_chars):
                    return False, f"Invalid characters in path for {operation}: {resolved_path}"
            
            # Check parent directory exists and is accessible
            parent_dir = os.path.dirname(resolved_path)
            if parent_dir and not os.path.exists(parent_dir):
                return False, f"Parent directory does not exist for {operation}: {parent_dir}"
            
            if parent_dir and not self._is_directory_writable(parent_dir):
                return False, f"Parent directory is not writable for {operation}: {parent_dir}"
            
            # If file exists, check permissions
            if os.path.exists(resolved_path):
                if os.path.isdir(resolved_path):
                    return False, f"Path is a directory, not a file for {operation}: {resolved_path}"
                
                # Check if it's a symbolic link (potential security risk)
                if os.path.islink(resolved_path):
                    link_target = os.path.realpath(resolved_path)
                    # Ensure link target is also within allowed boundaries
                    link_allowed = any(link_target.startswith(prefix) for prefix in allowed_prefixes)
                    if not link_allowed:
                        return False, f"Symbolic link target outside allowed directories for {operation}: {link_target}"
                
                if not os.access(resolved_path, os.R_OK):
                    return False, f"File is not readable for {operation}: {resolved_path}"
                
                if not os.access(resolved_path, os.W_OK):
                    return False, f"File is not writable for {operation}: {resolved_path}"
            
            self.logger.debug("File path validation successful", path=resolved_path, operation=operation)
            return True, ""
            
        except Exception as e:
            error_msg = f"Error validating path for {operation}: {str(e)}"
            self.logger.warning("Path validation failed", path=path, operation=operation, error=str(e))
            return False, error_msg
    
    def validate_directory_path(self, path: str, operation: str) -> Tuple[bool, str]:
        """
        Validate directory path and return success status with error message.
        Enhanced security validation to prevent path traversal attacks.
        
        Args:
            path: Directory path to validate
            operation: Description of the operation (for error messages)
            
        Returns:
            Tuple[bool, str]: (is_valid, error_message)
        """
        if not path or not path.strip():
            return False, f"Empty path provided for {operation}"
        
        try:
            original_path = path.strip()
            
            # Security check: detect path traversal attempts
            if '..' in original_path or '~' in original_path:
                # Allow ~ for home directory expansion but validate carefully
                if original_path.startswith('~'):
                    # Only allow simple home directory expansion
                    if not original_path.startswith('~/') and original_path != '~':
                        return False, f"Invalid home directory path for {operation}: {original_path}"
                elif '..' in original_path:
                    return False, f"Path traversal detected in path for {operation}: {original_path}"
            
            # Expand and resolve path
            resolved_path = os.path.abspath(os.path.expanduser(original_path))
            
            # Security check: ensure resolved path doesn't escape expected boundaries
            # Get the application's base directory as a security boundary
            app_base = os.path.abspath(os.path.dirname(__file__))
            user_home = os.path.abspath(os.path.expanduser("~"))
            temp_dir = os.path.abspath(tempfile.gettempdir())
            
            # Allow paths within user home, temp directory, or application directory
            allowed_prefixes = [user_home, temp_dir, app_base]
            
            # For download directories, allow additional common download locations
            if operation in ["download directory", "folder opening"]:
                if os.name == 'nt':
                    # Windows common download paths
                    allowed_prefixes.extend([
                        os.path.abspath("C:\\Users"),
                        os.path.abspath("D:\\"),
                        os.path.abspath("E:\\"),
                        os.path.abspath("F:\\")
                    ])
                else:
                    # Unix common download paths
                    allowed_prefixes.extend([
                        "/home",
                        "/media",
                        "/mnt",
                        "/opt"
                    ])
            
            # Check if resolved path is within allowed boundaries
            path_allowed = any(resolved_path.startswith(prefix) for prefix in allowed_prefixes)
            if not path_allowed:
                return False, f"Path outside allowed directories for {operation}: {resolved_path}"
            
            # Check if path is too long (Windows limitation)
            if len(resolved_path) > 248 and os.name == 'nt':  # Directory limit is shorter
                return False, f"Path too long for {operation} (Windows limit: 248 characters): {resolved_path}"
            
            # Check for invalid characters
            if os.name == 'nt':
                # On Windows, check for invalid characters
                invalid_chars = '<>"|?*'
                # Check for colon not in drive position (position 1)
                colon_positions = [i for i, char in enumerate(resolved_path) if char == ':']
                invalid_colon = any(pos != 1 for pos in colon_positions)
                if any(char in resolved_path for char in invalid_chars) or invalid_colon:
                    return False, f"Invalid characters in path for {operation}: {resolved_path}"
            else:
                # On Unix-like systems, check for null character and other problematic chars
                invalid_chars = ['\0', '\r', '\n']
                if any(char in resolved_path for char in invalid_chars):
                    return False, f"Invalid characters in path for {operation}: {resolved_path}"
            
            # If directory exists, check if it's accessible
            if os.path.exists(resolved_path):
                if not os.path.isdir(resolved_path):
                    return False, f"Path exists but is not a directory for {operation}: {resolved_path}"
                
                # Check if it's a symbolic link (potential security risk)
                if os.path.islink(resolved_path):
                    link_target = os.path.realpath(resolved_path)
                    # Ensure link target is also within allowed boundaries
                    link_allowed = any(link_target.startswith(prefix) for prefix in allowed_prefixes)
                    if not link_allowed:
                        return False, f"Symbolic link target outside allowed directories for {operation}: {link_target}"
                
                if not self._is_directory_writable(resolved_path):
                    return False, f"Directory is not writable for {operation}: {resolved_path}"
            
            self.logger.debug("Directory path validation successful", path=resolved_path, operation=operation)
            return True, ""
            
        except Exception as e:
            error_msg = f"Error validating directory path for {operation}: {str(e)}"
            self.logger.warning("Directory path validation failed", path=path, operation=operation, error=str(e))
            return False, error_msg
    
    def read_file_safe(self, path: str) -> Tuple[Optional[bytes], Optional[str]]:
        """
        Read file with proper error handling and context.
        
        Args:
            path: File path to read
            
        Returns:
            Tuple[Optional[bytes], Optional[str]]: (file_content, error_message)
        """
        try:
            # Validate path first
            is_valid, error_msg = self.validate_file_path(path, "reading")
            if not is_valid:
                return None, error_msg
            
            resolved_path = os.path.abspath(os.path.expanduser(path.strip()))
            
            # Check if file exists
            if not os.path.exists(resolved_path):
                error_msg = f"File does not exist: {resolved_path}"
                self.logger.warning("File read failed", path=resolved_path, error=error_msg)
                return None, error_msg
            
            # Read file
            with open(resolved_path, 'rb') as file:
                content = file.read()
            
            self.logger.debug("File read successfully", path=resolved_path, size=len(content))
            return content, None
            
        except PermissionError as e:
            error_msg = f"Permission denied reading file: {path} - {str(e)}"
            self.logger.warning("File read permission denied", path=path, error=str(e))
            return None, error_msg
            
        except OSError as e:
            error_msg = f"OS error reading file: {path} - {str(e)}"
            self.logger.warning("File read OS error", path=path, error=str(e))
            return None, error_msg
            
        except Exception as e:
            error_msg = f"Unexpected error reading file: {path} - {str(e)}"
            self.logger.error("File read unexpected error", path=path, error=str(e))
            return None, error_msg
    
    def write_file_safe(self, path: str, content: Union[str, bytes], atomic: bool = True) -> Tuple[bool, Optional[str]]:
        """
        Write file with proper error handling and atomic operations.
        
        Args:
            path: File path to write
            content: Content to write (string or bytes)
            atomic: Whether to use atomic write (write to temp file then move)
            
        Returns:
            Tuple[bool, Optional[str]]: (success, error_message)
        """
        try:
            # Validate path first
            is_valid, error_msg = self.validate_file_path(path, "writing")
            if not is_valid:
                return False, error_msg
            
            resolved_path = os.path.abspath(os.path.expanduser(path.strip()))
            
            # Convert content to bytes if needed
            if isinstance(content, str):
                content_bytes = content.encode('utf-8')
            else:
                content_bytes = content
            
            if atomic:
                # Atomic write: write to temp file then move
                temp_dir = os.path.dirname(resolved_path)
                with tempfile.NamedTemporaryFile(dir=temp_dir, delete=False) as temp_file:
                    temp_file.write(content_bytes)
                    temp_path = temp_file.name
                
                # Move temp file to final location
                shutil.move(temp_path, resolved_path)
            else:
                # Direct write
                with open(resolved_path, 'wb') as file:
                    file.write(content_bytes)
            
            self.logger.debug("File written successfully", path=resolved_path, size=len(content_bytes), atomic=atomic)
            return True, None
            
        except PermissionError as e:
            error_msg = f"Permission denied writing file: {path} - {str(e)}"
            self.logger.warning("File write permission denied", path=path, error=str(e))
            return False, error_msg
            
        except OSError as e:
            error_msg = f"OS error writing file: {path} - {str(e)}"
            self.logger.warning("File write OS error", path=path, error=str(e))
            return False, error_msg
            
        except Exception as e:
            error_msg = f"Unexpected error writing file: {path} - {str(e)}"
            self.logger.error("File write unexpected error", path=path, error=str(e))
            return False, error_msg
    
    def get_safe_download_directory(self, preferred_path: Optional[str] = None) -> str:
        """
        Get a safe download directory with fallback options.
        
        Args:
            preferred_path: Preferred download directory path
            
        Returns:
            str: Path to safe download directory
        """
        fallback_paths = [
            os.path.join(os.path.expanduser("~"), "Downloads"),
            os.path.join(os.path.expanduser("~"), "Documents", "Downloads"),
            tempfile.gettempdir(),
            os.getcwd()
        ]
        
        # If preferred path is provided, try it first
        if preferred_path and preferred_path.strip():
            try:
                return self.create_directory_safe(preferred_path.strip(), fallback_paths)
            except OSError:
                self.logger.warning("Preferred download directory failed, using fallbacks", path=preferred_path)
        
        # Try default application download directory
        try:
            app_download_dir = os.path.join(os.path.dirname(__file__), "..", "Downloads")
            return self.create_directory_safe(app_download_dir, fallback_paths)
        except OSError:
            # This should not happen since we have multiple fallbacks
            self.logger.error("All download directory options failed")
            raise
    
    def _is_directory_writable(self, path: str) -> bool:
        """
        Check if directory is writable by attempting to create a temporary file.
        
        Args:
            path: Directory path to check
            
        Returns:
            bool: True if directory is writable
        """
        try:
            # Try to create a temporary file in the directory
            with tempfile.NamedTemporaryFile(dir=path, delete=True):
                pass
            return True
        except (OSError, PermissionError):
            return False
    
    def check_file_exists_in_directory(self, directory: str, filename: str) -> Tuple[bool, Optional[str], List[str]]:
        """
        Check if a file with the same name already exists in the download directory.
        
        Args:
            directory: Directory path to check
            filename: Filename to check for
            
        Returns:
            Tuple[bool, Optional[str], List[str]]: 
                - exists: True if file exists
                - exact_path: Path to exact match (if exists)
                - similar_files: List of similar filenames found
        """
        if not directory or not filename:
            return False, None, []
        
        try:
            # Expand and resolve directory path
            resolved_dir = os.path.abspath(os.path.expanduser(directory.strip()))
            
            # Check if directory exists
            if not os.path.exists(resolved_dir) or not os.path.isdir(resolved_dir):
                return False, None, []
            
            # Check for exact match
            exact_path = os.path.join(resolved_dir, filename)
            exact_exists = os.path.exists(exact_path)
            
            # Find similar files (case-insensitive and partial matches)
            similar_files = []
            filename_lower = filename.lower()
            filename_base = os.path.splitext(filename)[0].lower()
            
            try:
                for existing_file in os.listdir(resolved_dir):
                    if os.path.isfile(os.path.join(resolved_dir, existing_file)):
                        existing_lower = existing_file.lower()
                        existing_base = os.path.splitext(existing_file)[0].lower()
                        
                        # Skip exact match (already handled)
                        if existing_file == filename:
                            continue
                        
                        # Check for similar names
                        if (existing_lower == filename_lower or  # Case-insensitive match
                            existing_base == filename_base or    # Same base name, different extension
                            filename_base in existing_base or    # Partial match
                            existing_base in filename_base):     # Reverse partial match
                            similar_files.append(existing_file)
                
                # Limit to most relevant matches
                similar_files = similar_files[:5]
                
            except (OSError, PermissionError) as e:
                self.logger.warning("Error listing directory contents", directory=resolved_dir, error=str(e))
            
            self.logger.debug(
                "File existence check completed",
                directory=resolved_dir,
                filename=filename,
                exact_exists=exact_exists,
                similar_count=len(similar_files)
            )
            
            return exact_exists, exact_path if exact_exists else None, similar_files
            
        except Exception as e:
            self.logger.warning("Error checking file existence", directory=directory, filename=filename, error=str(e))
            return False, None, []
    
    def get_file_info(self, file_path: str) -> Optional[Dict[str, Any]]:
        """
        Get information about an existing file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Dict with file information or None if file doesn't exist
        """
        try:
            if not os.path.exists(file_path) or not os.path.isfile(file_path):
                return None
            
            stat_info = os.stat(file_path)
            
            return {
                'size': stat_info.st_size,
                'size_human': format_file_size(stat_info.st_size),
                'modified': stat_info.st_mtime,
                'modified_human': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stat_info.st_mtime)),
                'path': file_path
            }
            
        except Exception as e:
            self.logger.warning("Error getting file info", file_path=file_path, error=str(e))
            return None
    
