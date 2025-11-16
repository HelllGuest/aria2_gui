"""
GUI Components Module - Handles UI components and layout.

Version: 1.0
Author: Anoop Kumar
License: MIT
"""

from __future__ import annotations

import math
import tkinter as tk
import tkinter.messagebox as messagebox
import webbrowser
from tkinter import scrolledtext, ttk
from typing import Any, Optional, Tuple

try:
    from .utils import create_action_button, create_browse_button, create_dialog_buttons
except ImportError:
    from utils import create_action_button, create_browse_button, create_dialog_buttons


class UIScaling:
    """Handles dynamic UI scaling based on screen resolution and DPI."""
    
    def __init__(self, root: tk.Tk):
        """
        Initialize UI scaling.
        
        Args:
            root: Root Tkinter window
        """
        self.root = root
        from .constants import BASE_DPI, BASE_RESOLUTION
        self._base_dpi = BASE_DPI
        self._base_resolution = BASE_RESOLUTION
        self._scale_factor = self._calculate_scale_factor()
        
    def _calculate_scale_factor(self) -> float:
        """
        Calculate the scale factor based on screen resolution and DPI.
        
        Returns:
            float: Scale factor for UI elements
        """
        try:
            # Get screen dimensions
            screen_width = self.root.winfo_screenwidth()
            screen_height = self.root.winfo_screenheight()
            
            # Get DPI (dots per inch)
            try:
                dpi = self.root.winfo_fpixels('1i')
            except:
                dpi = self._base_dpi
            
            # Calculate scale factors
            resolution_scale = min(
                screen_width / self._base_resolution[0],
                screen_height / self._base_resolution[1]
            )
            
            dpi_scale = dpi / self._base_dpi
            
            # Combine both factors with some smoothing
            combined_scale = math.sqrt(resolution_scale * dpi_scale)
            
            # Clamp the scale factor to reasonable bounds
            scale_factor = max(0.8, min(2.5, combined_scale))
            
            return scale_factor
            
        except Exception:
            # Fallback to default scale
            return 1.0
    
    def get_scaled_font_size(self, base_size: int = 9) -> int:
        """
        Get scaled font size.
        
        Args:
            base_size: Base font size
            
        Returns:
            int: Scaled font size
        """
        scaled_size = int(base_size * self._scale_factor)
        return max(8, min(24, scaled_size))  # Reasonable bounds
    
    def get_scaled_dimension(self, base_dimension: int) -> int:
        """
        Get scaled dimension (width, height, padding, etc.).
        
        Args:
            base_dimension: Base dimension in pixels
            
        Returns:
            int: Scaled dimension
        """
        return int(base_dimension * self._scale_factor)
    
    def get_font_tuple(self, family: str = "TkDefaultFont", base_size: int = 9, weight: str = "normal") -> Tuple[str, int, str]:
        """
        Get a scaled font tuple.
        
        Args:
            family: Font family
            base_size: Base font size
            weight: Font weight (normal, bold)
            
        Returns:
            Tuple[str, int, str]: Font tuple (family, size, weight)
        """
        return (family, self.get_scaled_font_size(base_size), weight)
    
    def center_window_on_parent(self, child_window: tk.Toplevel, parent_window: tk.Tk, 
                               width: int = None, height: int = None) -> None:
        """
        Center a child window on its parent window.
        
        Args:
            child_window: Child window to center
            parent_window: Parent window
            width: Child window width (if None, uses current width)
            height: Child window height (if None, uses current height)
        """
        try:
            # Update parent window to get accurate geometry
            parent_window.update_idletasks()
            
            # Get parent window geometry
            parent_x = parent_window.winfo_x()
            parent_y = parent_window.winfo_y()
            parent_width = parent_window.winfo_width()
            parent_height = parent_window.winfo_height()
            
            # Get child window dimensions
            if width is None or height is None:
                child_window.update_idletasks()
                if width is None:
                    width = child_window.winfo_reqwidth()
                if height is None:
                    height = child_window.winfo_reqheight()
            
            # Calculate center position
            center_x = parent_x + (parent_width - width) // 2
            center_y = parent_y + (parent_height - height) // 2
            
            # Ensure the window stays on screen
            screen_width = parent_window.winfo_screenwidth()
            screen_height = parent_window.winfo_screenheight()
            
            center_x = max(0, min(center_x, screen_width - width))
            center_y = max(0, min(center_y, screen_height - height))
            
            # Set window geometry
            child_window.geometry(f"{width}x{height}+{center_x}+{center_y}")
            
        except Exception:
            # Fallback to default positioning
            child_window.geometry(f"{width or 400}x{height or 300}")
    
    @property
    def scale_factor(self) -> float:
        """Get the current scale factor."""
        return self._scale_factor


class GUIComponents:
    """Manages GUI components and layout."""

    def __init__(self, root: tk.Tk, app: Any):
        """
        Initialize GUIComponents.

        Args:
            root: Root Tkinter window
            app: Parent application instance
        """
        self.root = root
        self.app = app

        self.ui_scaling = UIScaling(root)

    def create_menubar(self) -> None:
        """Create the menubar with all functions."""
        menubar = tk.Menu(self.root)

        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)

        file_menu.add_command(
            label="Open Download Folder", command=self.app.open_download_folder
        )
        file_menu.add_separator()
        file_menu.add_command(
            label="Exit", command=self.app.on_close
        )
        menubar.add_cascade(label="File", menu=file_menu)

        # Action menu
        action_menu = tk.Menu(menubar, tearoff=0)
        action_menu.add_command(
            label="Start Download",
            command=self.app.start_download,
        )
        action_menu.add_separator()
        action_menu.add_command(
            label="Clear Selected", command=self.app._clear_selected
        )
        menubar.add_cascade(label="Action", menu=action_menu)

        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="How to Use", command=self.show_how_to_use)
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self.show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)

    def show_how_to_use(self) -> None:
        """Show how to use guide."""
        guide = """
Advanced Aria2 GUI - Quick Start Guide

BASIC DOWNLOAD:
1. Paste URL in the URL field
2. Optional: Set download directory and filename
3. Click "Start Download"
4. Monitor progress in the downloads table

TORRENT DOWNLOAD:
1. Click "Add Torrent" button
2. Select your .torrent file
3. Download starts automatically

ADVANCED SETTINGS:
- File Allocation: Optimize disk performance
  - prealloc: Pre-allocate space (recommended)
  - trunc: Truncate to final size
  - falloc: Use system fallocate
  - none: No pre-allocation

- Max Concurrent: Limit simultaneous downloads (default: 5)
- Speed Limits: Control bandwidth (bytes/sec, 0 = unlimited)

AUTHENTICATION:
- HTTP Authentication: Username/password for protected sites
- Cookie File: Use browser cookies for login-required sites

DOWNLOAD MANAGEMENT:
- Pause/Resume individual or all downloads
- Remove completed downloads
- Open download location
- Real-time progress monitoring

TIPS:
- Use prealloc for better performance on most systems
- Set concurrent limit to 3-5 for optimal speed
- Export cookies from browser for YouTube/social media
- Choose fast storage (SSD) for download directory

TROUBLESHOOTING:
- Slow downloads? Reduce concurrent limit or remove speed limits
- Login required? Use cookie files from your browser
- Connection issues? Check URL accessibility in browser

For detailed instructions, see README.md in the application folder.
        """
        dialog = tk.Toplevel(self.root)
        dialog.title("How to Use")
        dialog.transient(self.root)
        dialog.grab_set()

        # Calculate scaled dimensions
        width = self.ui_scaling.get_scaled_dimension(600)
        height = self.ui_scaling.get_scaled_dimension(500)
        
        # Center the dialog on parent window
        self.ui_scaling.center_window_on_parent(dialog, self.root, width, height)

        # Create text widget with scaled font
        text_font = self.ui_scaling.get_font_tuple("TkDefaultFont", 9)
        text_widget = scrolledtext.ScrolledText(
            dialog, 
            wrap=tk.WORD, 
            padx=self.ui_scaling.get_scaled_dimension(10), 
            pady=self.ui_scaling.get_scaled_dimension(10),
            font=text_font
        )
        text_widget.pack(
            fill=tk.BOTH, 
            expand=True, 
            padx=self.ui_scaling.get_scaled_dimension(10), 
            pady=self.ui_scaling.get_scaled_dimension(10)
        )
        text_widget.insert(tk.END, guide)
        text_widget.config(state=tk.DISABLED)

        # Create close button
        close_btn = create_action_button(dialog, "Close", dialog.destroy, "close")
        close_btn.pack(pady=self.ui_scaling.get_scaled_dimension(10))

    def show_about(self) -> None:
        """Show redesigned about dialog with comprehensive information."""
        # Import version information
        try:
            from .version import APP_NAME, APP_VERSION, APP_AUTHOR, APP_LICENSE
        except ImportError:
            from version import APP_NAME, APP_VERSION, APP_AUTHOR, APP_LICENSE
            
        dialog = tk.Toplevel(self.root)
        dialog.title(f"About {APP_NAME}")
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.configure(bg="#F0F0F0")
        dialog.resizable(False, False)

        # Calculate scaled dimensions for larger window
        width = self.ui_scaling.get_scaled_dimension(600)
        height = self.ui_scaling.get_scaled_dimension(500)
        
        # Center the dialog on parent window
        self.ui_scaling.center_window_on_parent(dialog, self.root, width, height)

        # Main container with padding
        padding = self.ui_scaling.get_scaled_dimension(25)
        main_frame = tk.Frame(dialog, bg="#F0F0F0")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=padding, pady=padding)

        # Header section
        header_frame = tk.Frame(main_frame, bg="#F0F0F0")
        header_frame.pack(fill=tk.X, pady=(0, self.ui_scaling.get_scaled_dimension(20)))

        # Application title
        title_font = self.ui_scaling.get_font_tuple("Arial", 18, "bold")
        title_label = tk.Label(
            header_frame,
            text=APP_NAME,
            font=title_font,
            bg='#F0F0F0',
            fg='black'
        )
        title_label.pack()

        # Version and status
        version_font = self.ui_scaling.get_font_tuple("Arial", 11)
        version_label = tk.Label(
            header_frame,
            text=f"Version {APP_VERSION} - by {APP_AUTHOR}",
            font=version_font,
            bg='#F0F0F0',
            fg='black'
        )
        version_label.pack(pady=(5, 0))

        # Separator line
        separator = tk.Frame(main_frame, height=1, bg="black")
        separator.pack(fill=tk.X, pady=self.ui_scaling.get_scaled_dimension(15))

        # Description section
        desc_frame = tk.Frame(main_frame, bg="#F0F0F0")
        desc_frame.pack(fill=tk.X, pady=(0, self.ui_scaling.get_scaled_dimension(15)))

        desc_font = self.ui_scaling.get_font_tuple("Arial", 10)
        desc_label = tk.Label(
            desc_frame,
            text=(
                "A clean, professional graphical interface for aria2, the powerful\n"
                "multi-protocol download utility. Streamlined for essential functionality\n"
                "with an intuitive user experience."
            ),
            font=desc_font,
            bg='#F0F0F0',
            fg='black',
            justify=tk.CENTER
        )
        desc_label.pack()

        # Technical info section
        tech_frame = tk.Frame(main_frame, bg="#F0F0F0")
        tech_frame.pack(fill=tk.X, pady=(0, self.ui_scaling.get_scaled_dimension(15)))

        tech_title_font = self.ui_scaling.get_font_tuple("Arial", 11, "bold")
        tech_title = tk.Label(
            tech_frame,
            text="Technical Information",
            font=tech_title_font,
            bg='#F0F0F0',
            fg='black'
        )
        tech_title.pack()

        # Get system info
        import platform
        import sys
        
        python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        system_info = f"{platform.system()} {platform.release()}"
        
        tech_font = self.ui_scaling.get_font_tuple("Arial", 9)
        tech_text = tk.Label(
            tech_frame,
            text=(
                f"Python {python_version} on {system_info}\n"
                f"Built with tkinter GUI framework\n"
                f"Powered by aria2 download engine"
            ),
            font=tech_font,
            bg='#F0F0F0',
            fg='black',
            justify=tk.CENTER
        )
        tech_text.pack(pady=(5, 0))

        # License section
        license_frame = tk.Frame(main_frame, bg="#F0F0F0")
        license_frame.pack(fill=tk.X, pady=(0, self.ui_scaling.get_scaled_dimension(20)))

        license_title_font = self.ui_scaling.get_font_tuple("Arial", 11, "bold")
        license_title = tk.Label(
            license_frame,
            text="License & Credits",
            font=license_title_font,
            bg='#F0F0F0',
            fg='black'
        )
        license_title.pack()

        license_font = self.ui_scaling.get_font_tuple("Arial", 9)
        license_text = tk.Label(
            license_frame,
            text=(
                f"Released under {APP_LICENSE} License\n"
                f"Author: {APP_AUTHOR}\n"
                "Built on aria2 by Tatsuhiro Tsujikawa\n"
                "GUI framework: Python tkinter"
            ),
            font=license_font,
            bg='#F0F0F0',
            fg='black',
            justify=tk.CENTER
        )
        license_text.pack(pady=(5, 0))

        # Buttons section
        buttons_frame = tk.Frame(main_frame, bg="#F0F0F0")
        buttons_frame.pack(fill=tk.X)

        def open_project_home() -> None:
            """Open project home page in browser."""
            webbrowser.open_new("https://github.com/helllguest/aria2_gui")

        def open_aria2_home() -> None:
            """Open aria2 project page in browser."""
            webbrowser.open_new("https://aria2.github.io/")

        # Create centered button group
        button_padding = self.ui_scaling.get_scaled_dimension(10)
        
        # Center container for buttons
        center_frame = tk.Frame(buttons_frame, bg="#F0F0F0")
        center_frame.pack(expand=True)
        
        # Project home button
        home_btn = create_action_button(center_frame, "Project Home", open_project_home, "browse")
        home_btn.pack(side=tk.LEFT, padx=(0, button_padding))

        # Aria2 home button
        aria2_btn = create_action_button(center_frame, "About aria2", open_aria2_home, "browse")
        aria2_btn.pack(side=tk.LEFT, padx=(0, button_padding))

        # Close button
        close_btn = create_action_button(center_frame, "Close", dialog.destroy, "secondary")
        close_btn.pack(side=tk.LEFT)

    def build_basic_downloads_tab(self, parent: tk.Frame) -> None:
        """
        Build the basic downloads tab.

        Args:
            parent: Parent frame
        """

        # Create a paned window to split the tab into two sections
        paned = tk.PanedWindow(parent, orient=tk.VERTICAL, bg="#F0F0F0")
        paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Top section - Basic Download controls
        basic_frame = tk.Frame(paned, bg="#F0F0F0")
        paned.add(basic_frame)

        # URL input
        url_frame = tk.Frame(basic_frame, bg="#F0F0F0")
        url_frame.pack(fill=tk.X, padx=10, pady=5)

        tk.Label(
            url_frame, text="URL(s):", bg="#F0F0F0", fg="black"
        ).pack(anchor="w")

        # URL input container with entry and buttons
        url_input_frame = tk.Frame(url_frame, bg="#F0F0F0")
        url_input_frame.pack(fill=tk.X, pady=2)

        self.app.url_var = tk.StringVar()
        url_entry = tk.Entry(url_input_frame, textvariable=self.app.url_var)
        url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        # Clear URL button
        clear_btn = create_action_button(url_input_frame, "Clear", self.clear_url, "clear")
        clear_btn.pack(side=tk.RIGHT, padx=2)

        # File options
        file_frame = tk.Frame(basic_frame, bg="#F0F0F0")
        file_frame.pack(fill=tk.X, padx=10, pady=5)

        # Directory
        dir_frame = tk.Frame(file_frame, bg="#F0F0F0")
        dir_frame.pack(fill=tk.X, pady=2)

        tk.Label(
            dir_frame,
            text="Directory:",
            bg="#F0F0F0",
            fg="black",
            width=15,
        ).pack(side=tk.LEFT)

        self.app.dir_var = tk.StringVar(value=self.app.get_default_download_dir())
        dir_entry = tk.Entry(dir_frame, textvariable=self.app.dir_var)
        dir_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        browse_btn = create_browse_button(dir_frame, self.app._pick_dir)
        browse_btn.pack(side=tk.RIGHT)

        # Output file
        out_frame = tk.Frame(file_frame, bg="#F0F0F0")
        out_frame.pack(fill=tk.X, pady=2)

        tk.Label(
            out_frame,
            text="Output File:",
            bg="#F0F0F0",
            fg="black",
            width=15,
        ).pack(side=tk.LEFT)

        self.app.out_var = tk.StringVar()
        out_entry = tk.Entry(out_frame, textvariable=self.app.out_var)
        out_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        # Download options
        options_frame = tk.Frame(basic_frame, bg="#F0F0F0")
        options_frame.pack(fill=tk.X, padx=10, pady=5)

        # Split connections
        split_frame = tk.Frame(options_frame, bg="#F0F0F0")
        split_frame.pack(fill=tk.X, pady=2)

        tk.Label(
            split_frame,
            text="Split Connections:",
            bg="#F0F0F0",
            fg="black",
            width=15,
        ).pack(side=tk.LEFT)

        self.app.split_var = tk.StringVar(value="5")
        split_entry = tk.Entry(split_frame, textvariable=self.app.split_var, width=10)
        split_entry.pack(side=tk.LEFT, padx=5)

        tk.Label(
            split_frame, text="(1-100)", bg="#F0F0F0", fg="black"
        ).pack(side=tk.LEFT)

        # Max connections per server
        max_conn_frame = tk.Frame(options_frame, bg="#F0F0F0")
        max_conn_frame.pack(fill=tk.X, pady=2)

        tk.Label(
            max_conn_frame,
            text="Max Connections:",
            bg="#F0F0F0",
            fg="black",
            width=15,
        ).pack(side=tk.LEFT)

        self.app.max_conn_var = tk.StringVar(value="1")
        max_conn_entry = tk.Entry(
            max_conn_frame, textvariable=self.app.max_conn_var, width=10
        )
        max_conn_entry.pack(side=tk.LEFT, padx=5)

        tk.Label(
            max_conn_frame, text="(1-16)", bg="#F0F0F0", fg="black"
        ).pack(side=tk.LEFT)

        # Min split size
        min_split_frame = tk.Frame(options_frame, bg="#F0F0F0")
        min_split_frame.pack(fill=tk.X, pady=2)

        tk.Label(
            min_split_frame,
            text="Min Split Size:",
            bg="#F0F0F0",
            fg="black",
            width=15,
        ).pack(side=tk.LEFT)

        self.app.min_split_var = tk.StringVar(value="20M")
        min_split_entry = tk.Entry(
            min_split_frame, textvariable=self.app.min_split_var, width=10
        )
        min_split_entry.pack(side=tk.LEFT, padx=5)

        tk.Label(
            min_split_frame,
            text="(e.g., 20M, 1K)",
            bg="#F0F0F0",
            fg="black",
        ).pack(side=tk.LEFT)

        # File handling options
        file_options_frame = tk.Frame(options_frame, bg="#F0F0F0")
        file_options_frame.pack(fill=tk.X, pady=2)

        # Overwrite checkbox
        self.app.overwrite_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            file_options_frame,
            text="Overwrite existing files without asking",
            variable=self.app.overwrite_var,
            bg="#F0F0F0",
            fg="black",
        ).pack(side=tk.LEFT, padx=5)
        
        # Add a tooltip-like label for the overwrite option
        tk.Label(
            file_options_frame,
            text="(Skip file conflict dialogs)",
            bg="#F0F0F0",
            fg="gray",
        ).pack(side=tk.LEFT, padx=2)

        # All buttons in one row
        btn_frame = tk.Frame(basic_frame, bg="#F0F0F0")
        btn_frame.pack(fill=tk.X, padx=10, pady=10)

        # Create all buttons with consistent styling
        all_buttons = [
            ("Start Download", self.app._start_download),
            ("Add Torrent", self.app._add_torrent),
            ("Pause Selected", self.app._pause_selected),
            ("Resume Selected", self.app._resume_selected),
            ("Remove Selected", self.app._remove_selected),
            ("Clear Selected", self.app._clear_selected),
        ]

        # Create action buttons with appropriate styling
        for text, command in all_buttons:
            # Determine action type from button text
            action_type = "primary"
            text_lower = text.lower()
            if "start" in text_lower or "download" in text_lower:
                action_type = "start"
            elif "pause" in text_lower:
                action_type = "pause"
            elif "resume" in text_lower:
                action_type = "resume"
            elif "remove" in text_lower:
                action_type = "remove"
            elif "add" in text_lower:
                action_type = "add"
            elif "clear" in text_lower:
                action_type = "clear"
            elif "check" in text_lower or "status" in text_lower:
                action_type = "check"
            
            button = create_action_button(btn_frame, text, command, action_type)
            button.pack(side=tk.LEFT, padx=5)

        # Open download location button (right-aligned)
        open_btn = create_action_button(btn_frame, "Open Download Location", self.app.open_download_folder, "open")
        open_btn.pack(side=tk.RIGHT, padx=5)

        # Bottom section - Downloads table
        downloads_frame = tk.Frame(paned, bg="#F0F0F0")
        paned.add(downloads_frame)

        # Downloads table
        table_frame = tk.Frame(downloads_frame, bg="#F0F0F0")
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Create treeview with columns
        columns = ("url", "file", "progress", "speed", "status", "size", "elapsed", "eta")
        column_widths = (180, 120, 70, 80, 70, 70, 70, 80)

        self.app.tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", height=10
        )

        # Configure columns
        for col, width in zip(columns, column_widths):
            self.app.tree.heading(col, text=col.capitalize())
            self.app.tree.column(col, width=width)

        self.app.tree.pack(fill=tk.BOTH, expand=True)

        # Scrollbar for table
        scrollbar = ttk.Scrollbar(
            table_frame, orient=tk.VERTICAL, command=self.app.tree.yview
        )
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.app.tree.configure(yscrollcommand=scrollbar.set)

    def build_advanced_auth_tab(self, parent: tk.Frame) -> None:
        """
        Build the advanced settings and authentication tab.

        Args:
            parent: Parent frame
        """

        # Create a paned window to split the tab into two sections
        paned = tk.PanedWindow(parent, orient=tk.VERTICAL, bg="#F0F0F0")
        paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Top section - Advanced Settings
        advanced_frame = tk.Frame(paned, bg="#F0F0F0")
        paned.add(advanced_frame)

        # File allocation
        alloc_frame = tk.Frame(advanced_frame, bg="#F0F0F0")
        alloc_frame.pack(fill=tk.X, padx=10, pady=5)

        tk.Label(
            alloc_frame,
            text="File Allocation:",
            bg="#F0F0F0",
            fg="black",
            width=15,
        ).pack(side=tk.LEFT)

        self.app.alloc_var = tk.StringVar(value="prealloc")
        alloc_combo = ttk.Combobox(
            alloc_frame,
            textvariable=self.app.alloc_var,
            values=["none", "prealloc", "trunc", "falloc"],
            width=15,
            state="readonly",
        )
        alloc_combo.pack(side=tk.LEFT, padx=5)

        # Max concurrent downloads
        concurrent_frame = tk.Frame(advanced_frame, bg="#F0F0F0")
        concurrent_frame.pack(fill=tk.X, padx=10, pady=5)

        tk.Label(
            concurrent_frame,
            text="Max Concurrent:",
            bg="#F0F0F0",
            fg="black",
            width=15,
        ).pack(side=tk.LEFT)

        self.app.concurrent_var = tk.StringVar(value="5")
        concurrent_entry = tk.Entry(
            concurrent_frame, textvariable=self.app.concurrent_var, width=10
        )
        concurrent_entry.pack(side=tk.LEFT, padx=5)

        # Speed limits
        speed_frame = tk.Frame(advanced_frame, bg="#F0F0F0")
        speed_frame.pack(fill=tk.X, padx=10, pady=5)

        tk.Label(
            speed_frame,
            text="Speed Limits:",
            bg="#F0F0F0",
            fg="black",
        ).pack(anchor="w")

        # Speed limit entries
        speed_limits = [
            ("Download Limit:", "dl_speed_var"),
            ("Upload Limit:", "ul_speed_var"),
        ]

        for text, var_name in speed_limits:
            frame = tk.Frame(speed_frame, bg="#F0F0F0")
            frame.pack(fill=tk.X, pady=2)

            tk.Label(
                frame, text=text, bg="#F0F0F0", fg="black", width=15
            ).pack(side=tk.LEFT)

            setattr(self.app, var_name, tk.StringVar(value="0"))
            entry = tk.Entry(frame, textvariable=getattr(self.app, var_name), width=10)
            entry.pack(side=tk.LEFT, padx=5)

            tk.Label(
                frame,
                text="bytes/sec (0=unlimited)",
                bg="#F0F0F0",
                fg="black",
            ).pack(side=tk.LEFT)

        # Bottom section - Authentication
        auth_frame = tk.Frame(paned, bg="#F0F0F0")
        paned.add(auth_frame)

        # Authentication sections
        auth_sections = [
            ("HTTP Authentication", "http_user_var", "http_pass_var"),
        ]

        for title, user_var, pass_var in auth_sections:
            section_frame = tk.LabelFrame(
                auth_frame, text=title, bg="#F0F0F0", fg="black"
            )
            section_frame.pack(fill=tk.X, padx=10, pady=5)

            # Username
            user_frame = tk.Frame(section_frame, bg="#F0F0F0")
            user_frame.pack(fill=tk.X, padx=5, pady=2)

            tk.Label(
                user_frame,
                text="Username:",
                bg="#F0F0F0",
                fg="black",
                width=10,
            ).pack(side=tk.LEFT)

            setattr(self.app, user_var, tk.StringVar())
            user_entry = tk.Entry(
                user_frame, textvariable=getattr(self.app, user_var), width=20
            )
            user_entry.pack(side=tk.LEFT, padx=5)

            # Password
            pass_frame = tk.Frame(section_frame, bg="#F0F0F0")
            pass_frame.pack(fill=tk.X, padx=5, pady=2)

            tk.Label(
                pass_frame,
                text="Password:",
                bg="#F0F0F0",
                fg="black",
                width=10,
            ).pack(side=tk.LEFT)

            setattr(self.app, pass_var, tk.StringVar())
            pass_entry = tk.Entry(
                pass_frame, textvariable=getattr(self.app, pass_var), width=20, show="*"
            )
            pass_entry.pack(side=tk.LEFT, padx=5)

        # Cookies
        cookie_frame = tk.LabelFrame(
            auth_frame, text="Cookies", bg="#F0F0F0", fg="black"
        )
        cookie_frame.pack(fill=tk.X, padx=10, pady=5)

        cookie_file_frame = tk.Frame(cookie_frame, bg="#F0F0F0")
        cookie_file_frame.pack(fill=tk.X, padx=5, pady=2)

        tk.Label(
            cookie_file_frame,
            text="Cookie File:",
            bg="#F0F0F0",
            fg="black",
            width=10,
        ).pack(side=tk.LEFT)

        self.app.cookie_file_var = tk.StringVar()
        cookie_file_entry = tk.Entry(
            cookie_file_frame, textvariable=self.app.cookie_file_var, width=40
        )
        cookie_file_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        cookie_browse_btn = create_browse_button(cookie_file_frame, self.app._pick_cookie_file)
        cookie_browse_btn.pack(side=tk.RIGHT)

    def clear_url(self) -> None:
        """Clear the URL input field."""
        try:
            current_url = self.app.url_var.get().strip()
            
            if current_url:
                self.app.url_var.set("")
                if hasattr(self.app, '_log_debug'):
                    self.app._log_debug("URL field cleared", previous_url=current_url)
                
                tk.messagebox.showinfo("URL Cleared", "URL field has been cleared.")
            else:
                tk.messagebox.showinfo("Already Empty", "URL field is already empty.")
        except Exception as e:
            print(f"Error clearing URL: {e}")
            tk.messagebox.showerror("Error", f"Failed to clear URL: {e}")
    
    def create_scaled_dialog(self, title: str, width: int = 500, height: int = 400) -> tk.Toplevel:
        """
        Create a scaled and centered dialog window.
        
        Args:
            title: Dialog window title
            width: Base width in pixels
            height: Base height in pixels
            
        Returns:
            tk.Toplevel: Configured dialog window
        """
        dialog = tk.Toplevel(self.root)
        dialog.title(title)
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Calculate scaled dimensions
        scaled_width = self.ui_scaling.get_scaled_dimension(width)
        scaled_height = self.ui_scaling.get_scaled_dimension(height)
        
        # Center the dialog on parent window
        self.ui_scaling.center_window_on_parent(dialog, self.root, scaled_width, scaled_height)
        
        return dialog
    
    def get_scaled_font(self, family: str = "TkDefaultFont", base_size: int = 9, weight: str = "normal") -> Tuple[str, int, str]:
        """
        Get a scaled font tuple for external use.
        
        Args:
            family: Font family
            base_size: Base font size
            weight: Font weight
            
        Returns:
            Tuple[str, int, str]: Scaled font tuple
        """
        return self.ui_scaling.get_font_tuple(family, base_size, weight)
    
    def get_scaled_padding(self, base_padding: int = 10) -> int:
        """
        Get scaled padding for external use.
        
        Args:
            base_padding: Base padding in pixels
            
        Returns:
            int: Scaled padding
        """
        return self.ui_scaling.get_scaled_dimension(base_padding)