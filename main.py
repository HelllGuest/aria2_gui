#!/usr/bin/env python3
"""
Advanced Aria2 GUI - Main Launcher

A comprehensive graphical interface for aria2, the powerful multi-protocol download utility.

Version: 1.0
Author: Anoop Kumar
License: MIT
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
import time
from typing import Any, Callable, Optional

# Add src directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Global variables for performance tracking
start_time = time.time()

def record_milestone(name: str) -> None:
    """Record a startup milestone for performance tracking."""
    if '--timing' in sys.argv:
        if 'startup_milestones' not in globals():
            global startup_milestones
            startup_milestones = {}
        startup_milestones[name] = time.time() - start_time
        print(f"[TIMING] {name}: {startup_milestones[name]:.4f}s")

record_milestone("imports_start")

# Import tkinter first for faster UI initialization
import tkinter as tk

record_milestone("tkinter_imported")

def signal_handler(signum: int, frame: Any) -> None:
    """Handle system signals to ensure cleanup."""
    print(f"\nReceived signal {signum}, cleaning up...")
    try:
        # Import psutil only when needed
        import psutil
        
        # Batch process termination for better performance
        aria2c_processes = []
        for proc in psutil.process_iter(['pid', 'name']):
            try:
                if proc.info['name'] and 'aria2c' in proc.info['name'].lower():
                    aria2c_processes.append(proc)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        
        # Kill all processes at once
        for proc in aria2c_processes:
            print(f"Killing aria2c process: {proc.info['pid']}")
            try:
                proc.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
    except Exception as e:
        print(f"Error during signal cleanup: {e}")
    sys.exit(0)


def trace_calls(frame: Any, event: str, arg: Any) -> Optional[Callable]:
    """Trace function calls for debugging."""
    if event != 'line':
        return trace_calls
    co = frame.f_code
    filename = co.co_filename
    lineno = frame.f_lineno
    name = co.co_name
    print(f'[TRACE] {filename}:{lineno} in {name}')
    return trace_calls


def main() -> None:
    """Main entry point for the application."""
    # Parse arguments first to determine debug mode
    parser = argparse.ArgumentParser(description='Advanced Aria2 GUI')
    parser.add_argument('--debug', action='store_true', 
                        help='Enable line-by-line tracing for debugging')
    parser.add_argument('--profile', action='store_true',
                        help='Enable performance profiling')
    parser.add_argument('--timing', action='store_true',
                        help='Show detailed startup timing information')
    parser.add_argument('--optimize', action='store_true',
                        help='Enable additional performance optimizations')
    args = parser.parse_args()
    
    # Only record milestones if timing is enabled
    if args.timing:
        record_milestone("main_start")
    
    if args.debug:
        print('[TRACE] main() start')


    # Setup profiling if requested
    if args.profile:
        import cProfile
        import pstats
        profile = cProfile.Profile()
        profile.enable()
        record_milestone("profiling_enabled")

    # Setup debug tracing if requested
    if args.debug:
        print('[DEBUG] Line-by-line tracing enabled')
        sys.settrace(trace_calls)
        record_milestone("debug_tracing_enabled")

    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)   # Ctrl+C
    signal.signal(signal.SIGTERM, signal_handler)  # Termination signal
    record_milestone("signal_handlers_registered")
    
    # Apply additional optimizations if requested
    if args.optimize:
        # Reduce garbage collection frequency for faster startup
        import gc
        gc.disable()
        record_milestone("gc_disabled")
    
    # Create the Tkinter root window
    if args.debug:
        print('[TRACE] Creating Tk root')
    root = tk.Tk()
    if args.timing:
        record_milestone("tk_root_created")
    
    # Import the main application class only when needed
    if args.debug:
        print('[TRACE] Importing AdvancedAria2GUI')
    from src.app import AdvancedAria2GUI
    if args.timing:
        record_milestone("app_imported")
    
    # Create the application instance
    if args.debug:
        print('[TRACE] Instantiating AdvancedAria2GUI')
    AdvancedAria2GUI(root)
    if args.timing:
        record_milestone("app_instantiated")
    
    # Re-enable garbage collection if it was disabled
    if args.optimize:
        def enable_gc():
            """Re-enable garbage collection after UI initialization."""
            import gc
            gc.enable()
            gc.collect()
            record_milestone("gc_enabled")
        
        # Schedule garbage collection to be re-enabled after UI is built
        root.after(5000, enable_gc)
    
    # Enter the main event loop
    if args.debug:
        print('[TRACE] Entering mainloop')
    if args.timing:
        record_milestone("entering_mainloop")
    root.mainloop()
    if args.debug:
        print('[TRACE] mainloop exited')
    if args.timing:
        record_milestone("mainloop_exited")

    # Output profiling results if requested
    if args.profile:
        profile.disable()
        stats = pstats.Stats(profile)
        stats.sort_stats('cumulative')
        stats.print_stats(30)  # Print top 30 functions
        stats.dump_stats('profile_results.prof')
        print('\nProfile data saved to profile_results.prof')
        print('Use snakeviz profile_results.prof to visualize')
    
    # Print timing summary if requested
    if args.timing and 'startup_milestones' in globals():
        print("\nStartup Timing Summary:")
        print("-" * 50)
        print(f"{'Milestone':<30} {'Time (s)':<10} {'Delta (s)':<10}")
        print("-" * 50)
        
        prev_time = 0
        for name, time_val in sorted(startup_milestones.items(), key=lambda x: x[1]):
            delta = time_val - prev_time
            print(f"{name:<30} {time_val:<10.4f} {delta:<10.4f}")
            prev_time = time_val
        
        print("-" * 50)
        print(f"Total startup time: {prev_time:.4f}s")


if __name__ == '__main__':
    main()