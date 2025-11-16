"""
Application constants and configuration values.

Version: 1.0
Author: Anoop Kumar
License: MIT
"""

# Performance and memory management
MEMORY_CLEANUP_INTERVAL = 300.0  # 5 minutes in seconds

MAX_DOWNLOAD_HISTORY = 100  # Maximum download history entries

# Polling intervals
ACTIVE_POLLING_INTERVAL = 1.0  # Polling when downloads active
IDLE_POLLING_INTERVAL = 3.0  # Polling when idle

# Network and RPC settings
MAX_RETRIES = 3  # Maximum retry attempts
RETRY_DELAY = 2.0  # Delay between retries in seconds
RPC_TIMEOUT = 10.0  # RPC request timeout in seconds
MAX_RPC_CALLS_PER_MINUTE = 300  # Rate limiting for RPC calls

# Default aria2 configuration
DEFAULT_ARIA2_VERSION = "1.37.0"
DEFAULT_ARIA2_TAG = f"release-{DEFAULT_ARIA2_VERSION}"

# Process cache settings
PROCESS_CACHE_TTL = 5  # Process cache TTL in seconds

# UI scaling
BASE_DPI = 96  # Standard Windows DPI
BASE_RESOLUTION = (1920, 1080)  # Base resolution for scaling