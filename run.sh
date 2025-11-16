#!/bin/bash

echo "Advanced Aria2 GUI - Starting..."
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed"
    echo "Please install Python 3.8+ using your system package manager:"
    echo "  Ubuntu/Debian: sudo apt install python3 python3-pip"
    echo "  CentOS/RHEL:   sudo yum install python3 python3-pip"
    echo "  macOS:         brew install python3"
    echo ""
    read -p "Press Enter to exit..."
    exit 1
fi

# Show Python version
PYTHON_VERSION=$(python3 --version)
echo "Found: $PYTHON_VERSION"

# Check if pip is available
if ! command -v pip3 &> /dev/null; then
    echo "ERROR: pip3 is not installed"
    echo "Please install pip3 using your system package manager"
    echo ""
    read -p "Press Enter to exit..."
    exit 1
fi

# Check if dependencies are installed
echo "Checking dependencies..."
if ! python3 -c "import requests, psutil" 2>/dev/null; then
    echo "Installing dependencies..."
    pip3 install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "ERROR: Failed to install dependencies"
        echo "Please run: pip3 install -r requirements.txt"
        echo ""
        read -p "Press Enter to exit..."
        exit 1
    fi
else
    echo "Dependencies OK"
fi

echo "Starting Advanced Aria2 GUI..."
echo ""
python3 main.py

echo ""
echo "Application closed."
read -p "Press Enter to exit..."