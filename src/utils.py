"""
Utility functions used across the application.

Version: 1.0
Author: Anoop Kumar
License: MIT
"""

from __future__ import annotations

import os
import platform
import subprocess
import tkinter as tk
from tkinter import ttk
from typing import Optional, Callable, Dict, Any, Tuple

try:
    from .ui_styles import UITheme
except ImportError:
    from ui_styles import UITheme


def open_file_explorer(path: str, timeout: int = 10) -> None:
    """
    Open file explorer at the specified path.
    Args:
        path: Directory path to open
        timeout: Timeout for subprocess operations
    Raises:
        Various subprocess and OS exceptions
    """
    if platform.system() == "Windows":
        os.startfile(path)
    elif platform.system() == "Darwin":
        subprocess.run(["open", path], check=True, timeout=timeout)
    else:
        subprocess.run(["xdg-open", path], check=True, timeout=timeout)


def format_file_size(size_bytes: int) -> str:
    """
    Format file size in human-readable format.
    
    Args:
        size_bytes: Size in bytes
        
    Returns:
        Human-readable size string
    """
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(size_bytes)
    
    while size >= 1024.0 and i < len(size_names) - 1:
        size /= 1024.0
        i += 1
    
    return f"{size:.1f} {size_names[i]}"


def format_speed(speed_bytes_per_sec: int) -> str:
    """
    Format download speed in human-readable format.
    
    Args:
        speed_bytes_per_sec: Speed in bytes per second
        
    Returns:
        Human-readable speed string
    """
    if speed_bytes_per_sec == 0:
        return "0 B/s"
    
    if speed_bytes_per_sec >= 1024 * 1024:  # MB/s
        return f"{speed_bytes_per_sec // (1024 * 1024)} MB/s"
    elif speed_bytes_per_sec >= 1024:  # KB/s
        return f"{speed_bytes_per_sec // 1024} KB/s"
    else:  # B/s
        return f"{speed_bytes_per_sec} B/s"


def format_time_duration(seconds: int) -> str:
    """
    Format time duration in human-readable format.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        str: Formatted duration (e.g., "2h 30m", "45s", "1d 3h")
    """
    if seconds < 0:
        return "Unknown"
    
    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:  # Less than 1 hour
        minutes = seconds // 60
        secs = seconds % 60
        if secs == 0:
            return f"{minutes}m"
        return f"{minutes}m {secs}s"
    elif seconds < 86400:  # Less than 1 day
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        if minutes == 0:
            return f"{hours}h"
        return f"{hours}h {minutes}m"
    else:  # 1 day or more
        days = seconds // 86400
        hours = (seconds % 86400) // 3600
        if hours == 0:
            return f"{days}d"
        return f"{days}d {hours}h"


def calculate_eta(completed_bytes: int, total_bytes: int, speed_bytes_per_sec: int) -> str:
    """
    Calculate estimated time of arrival (ETA) for download completion.
    
    Args:
        completed_bytes: Bytes already downloaded
        total_bytes: Total bytes to download
        speed_bytes_per_sec: Current download speed in bytes per second
        
    Returns:
        str: Formatted ETA (e.g., "2h 30m", "Unknown")
    """
    if total_bytes <= 0 or completed_bytes >= total_bytes:
        return "Complete"
    
    if speed_bytes_per_sec <= 0:
        return "Unknown"
    
    remaining_bytes = total_bytes - completed_bytes
    eta_seconds = remaining_bytes // speed_bytes_per_sec
    
    return format_time_duration(eta_seconds)


def validate_numeric_input(value: str, min_val: int = None, max_val: int = None) -> Tuple[bool, Optional[str]]:
    """
    Validate numeric input with optional bounds checking.
    
    Args:
        value: String value to validate
        min_val: Minimum allowed value
        max_val: Maximum allowed value
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not value.strip():
        return True, None  # Empty is often valid
    
    if not value.strip().isdigit():
        return False, "Must be a positive integer"
    
    try:
        num_val = int(value.strip())
        
        if min_val is not None and num_val < min_val:
            return False, f"Must be at least {min_val}"
        
        if max_val is not None and num_val > max_val:
            return False, f"Must be at most {max_val}"
        
        return True, None
        
    except ValueError:
        return False, "Invalid number format"

# Initialize theme instance
_theme = UITheme()


def create_button(
    parent: tk.Widget,
    text: str,
    command: Callable,
    button_type: str = "primary",
    **kwargs
) -> tk.Button:
    """
    Create a styled button with consistent theming.
    
    Args:
        parent: Parent widget
        text: Button text
        command: Button command callback
        button_type: Button style type (primary, success, danger, secondary, browse)
        **kwargs: Additional button options
        
    Returns:
        Configured tk.Button instance
    """
    # Get base style for button type
    style = _theme.get_button_style(button_type)
    
    # Extract only valid tkinter Button options
    valid_options = {
        'bg': style['bg'],
        'fg': style['fg'],
        'relief': style['relief'],
        'borderwidth': style['borderwidth'],
    }
    
    # Only add padding if specified in style (otherwise use defaults)
    if 'padx' in style:
        valid_options['padx'] = style['padx']
    if 'pady' in style:
        valid_options['pady'] = style['pady']
    
    # Merge with any custom kwargs
    button_config = {**valid_options, **kwargs}
    
    # Create button
    button = tk.Button(parent, text=text, command=command, **button_config)
    
    # No hover effects - buttons remain static
    
    return button


def create_button_group(
    parent: tk.Widget,
    buttons: list[tuple[str, Callable, str]],
    pack_side: str = tk.LEFT,
    padx: int = 5,
    pady: int = 0
) -> list[tk.Button]:
    """
    Create a group of buttons with consistent styling.
    
    Args:
        parent: Parent widget
        buttons: List of (text, command, button_type) tuples
        pack_side: Side to pack buttons (LEFT, RIGHT, TOP, BOTTOM)
        padx: Horizontal padding
        pady: Vertical padding
        
    Returns:
        List of created button widgets
    """
    created_buttons = []
    
    for text, command, button_type in buttons:
        button = create_button(parent, text, command, button_type)
        button.pack(side=pack_side, padx=padx, pady=pady)
        created_buttons.append(button)
    
    return created_buttons


def create_browse_button(
    parent: tk.Widget,
    command: Callable,
    text: str = "Browse"
) -> tk.Button:
    """
    Create a standardized browse button.
    
    Args:
        parent: Parent widget
        command: Browse command callback
        text: Button text (default: "Browse")
        
    Returns:
        Configured browse button
    """
    return create_button(parent, text, command, "browse")


def create_action_button(
    parent: tk.Widget,
    text: str,
    command: Callable,
    action_type: str = "primary"
) -> tk.Button:
    """
    Create an action button with appropriate styling based on action type.
    
    Args:
        parent: Parent widget
        text: Button text
        command: Button command
        action_type: Type of action (start, stop, pause, resume, remove, clear)
        
    Returns:
        Styled action button
    """
    # Map action types to button styles
    action_style_map = {
        'start': 'success',
        'download': 'success',
        'add': 'success',
        'resume': 'success',
        'stop': 'danger',
        'pause': 'secondary',
        'remove': 'danger',
        'delete': 'danger',
        'clear': 'secondary',
        'cancel': 'secondary',
        'close': 'secondary',
        'browse': 'browse',
        'check': 'primary',
        'status': 'primary',
        'open': 'browse',
    }
    
    # Determine button style based on action type or text
    button_type = action_style_map.get(action_type.lower(), 'primary')
    
    # Also check text for common action words if action_type is generic
    if action_type == 'primary':
        text_lower = text.lower()
        for action, style in action_style_map.items():
            if action in text_lower:
                button_type = style
                break
    
    return create_button(parent, text, command, button_type)


def create_dialog_buttons(
    parent: tk.Widget,
    buttons: list[tuple[str, Callable]],
    align_right: bool = True
) -> list[tk.Button]:
    """
    Create standardized dialog buttons (OK, Cancel, Close, etc.).
    
    Args:
        parent: Parent widget
        buttons: List of (text, command) tuples
        align_right: Whether to align buttons to the right
        
    Returns:
        List of created dialog buttons
    """
    button_frame = tk.Frame(parent)
    button_frame.pack(fill=tk.X, padx=10, pady=10)
    
    created_buttons = []
    
    for text, command in buttons:
        # Determine button type based on common dialog button text
        if text.lower() in ['ok', 'apply', 'save', 'yes']:
            button_type = 'success'
        elif text.lower() in ['cancel', 'no', 'close']:
            button_type = 'secondary'
        elif text.lower() in ['delete', 'remove']:
            button_type = 'danger'
        else:
            button_type = 'primary'
        
        button = create_button(button_frame, text, command, button_type)
        
        if align_right:
            button.pack(side=tk.RIGHT, padx=5)
        else:
            button.pack(side=tk.LEFT, padx=5)
        
        created_buttons.append(button)
    
    return created_buttons