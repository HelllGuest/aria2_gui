"""
UI Styles and Theme Management

Centralized theme system for consistent styling across the application.

Version: 1.0
Author: Anoop Kumar
License: MIT
"""

from typing import Dict, Any


class UITheme:
    """Centralized theme management for consistent UI styling."""
    
    def __init__(self):
        """Initialize the UI theme with default colors and styles."""
        # Simplified color definitions (removed unused hover/active colors)
        self._colors = {
            'primary': '#2563eb',
            'success': '#16a34a', 
            'danger': '#dc2626',
            'secondary': '#6b7280',
            'browse': '#7c3aed',
        }

        
        # Simplified button styles (removed unused hover/active colors)
        self._base_style = {
            'bg': '#F0F0F0',
            'fg': 'black',
            'relief': 'raised',
            'borderwidth': 1,
        }
        
        # All button types use the same style now
        self._button_styles = {
            'primary': self._base_style.copy(),
            'success': self._base_style.copy(),
            'danger': self._base_style.copy(),
            'secondary': self._base_style.copy(),
            'browse': self._base_style.copy(),
        }

    def get_button_style(self, button_type: str) -> Dict[str, Any]:
        """Get button style configuration for a specific button type."""
        return self._button_styles.get(button_type, self._button_styles['primary']).copy()
    
    def get_button_styles(self) -> Dict[str, Dict[str, Any]]:
        """Get all button styles."""
        return {k: v.copy() for k, v in self._button_styles.items()}


# Global theme instance
theme = UITheme()