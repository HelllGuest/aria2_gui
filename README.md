# Advanced Aria2 GUI

**Version:** 1.0  
**Author:** Anoop Kumar  
**License:** MIT

A clean, graphical interface for aria2, the powerful multi-protocol download utility. This streamlined version focuses on essential functionality with an intuitive user interface.

## Screenshots

### Main Interface
![Main Downloads Interface](screenshots/main-interface.png)

## Features

### **Core Download Management**

- **Multi-protocol support**: HTTP, HTTPS, FTP, Torrent
- **Concurrent downloads**: Manage multiple downloads simultaneously
- **Resume capability**: Manually resume interrupted downloads
- **Real-time monitoring**: Live progress tracking with speed and status updates

### **Essential Settings**

- **File allocation**: Optimize disk performance (prealloc, trunc, falloc, none)
- **Speed limits**: Control download and upload bandwidth
- **Concurrent limits**: Set maximum simultaneous downloads
- **HTTP authentication**: Username/password for protected sites
- **Cookie support**: Use browser cookies for authenticated downloads

### **Streamlined Interface**

- **Clean design**: Focused on essential features only
- **Two main tabs**: Downloads and Advanced Settings
- **Intuitive controls**: Easy-to-use buttons and forms
- **System integration**: Native look and feel

## Installation

### Prerequisites

- **Python 3.8+** (Python 3.9+ recommended)
- **Windows, macOS, or Linux**

### Quick Start

1. **Clone or download** the project
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Run the application**:
   ```bash
   python main.py
   ```

### Alternative Run Methods

- **Windows**: Double-click `run.bat` or run `run.ps1` in PowerShell
- **Unix/Linux/macOS**: Run `./run.sh` or `bash run.sh`

## How to Use

### **Basic Downloads**

1. **Start the application** using any of the run methods above
2. **Enter download URL** in the URL field
3. **Optional**: Set output filename and download directory
4. **Click "Start Download"** to begin
5. **Monitor progress** in the downloads table

### **Advanced Configuration**

#### **Performance Settings**

- **File Allocation**: Choose allocation method for better performance
  - `prealloc`: Pre-allocate disk space (recommended)
  - `trunc`: Truncate file to final size
  - `falloc`: Use fallocate system call
  - `none`: No pre-allocation

#### **Resource Management**

- **Max Concurrent Downloads**: Limit simultaneous downloads (default: 5)
- **Speed Limits**: Set download/upload limits in bytes/sec (0 = unlimited)

#### **Authentication**

- **HTTP Authentication**: Enter username/password for protected sites
- **Cookie Files**: Select browser cookie files for authenticated downloads

### **Torrent Downloads**

1. **Click "Add Torrent"** button
2. **Select .torrent file** from your computer
3. **Configure settings** if needed
4. **Download starts automatically**

### **Download Management**

The application provides comprehensive download control through an intuitive button interface. All download control buttons are conveniently located in a single row above the downloads table.

#### **Download Control Buttons**

**Starting Downloads:**
- **Start Download**: Begin downloading from the entered URL(s)
- **Add Torrent**: Select and add a .torrent file for download

**Managing Active Downloads:**
- **Pause Selected**: Temporarily pause selected downloads (can be resumed later)
- **Resume Selected**: Resume previously paused downloads

**Removing Downloads:**
- **Remove Selected**: 🔴 **Forcefully stops and removes** selected downloads
  - Immediately **cancels active downloads** that are currently running
  - Removes downloads from aria2's active queue
  - Use when you want to **abort/cancel** downloads in progress
  - ⚠️ **Warning**: This will interrupt and stop active downloads

- **Clear Selected**: 🟡 **Gently cleans up** selected downloads from the list
  - Only removes **completed or stopped** downloads from the history
  - **Does NOT interrupt** active downloads
  - Use for **housekeeping** and organizing your download list
  - Safe to use - won't affect ongoing downloads

#### **Quick Access**

- **Open Download Location**: Open the download folder in your system's file explorer

#### **When to Use Which Button**

**Use "Remove Selected" when:**
- You want to **cancel** a download that's currently running
- You need to **stop** downloads that are waiting in the queue
- You want to **abort** downloads due to errors or changed plans

**Use "Clear Selected" when:**
- You want to **clean up** completed downloads from the interface
- You need to **organize** your download history
- You want to **remove clutter** without affecting active downloads

## Configuration Files

The application automatically manages configuration files in your system:

- **Windows**: `%APPDATA%/aria2_gui/`
- **macOS**: `~/Library/Application Support/aria2_gui/`
- **Linux**: `~/.config/aria2_gui/`

## Supported Protocols

- **HTTP/HTTPS**: Standard web downloads
- **FTP**: File transfer protocol (GUI supports anonymous FTP, authenticated FTP can be configured in aria2)
- **BitTorrent**: Torrent file downloads
- **Magnet Links**: Torrent magnet URLs

## Tips for Best Performance

### **Speed Optimization**

- Use **prealloc** file allocation for better disk performance
- Set appropriate **concurrent download limits** (3-8 depending on your system)
- Configure **speed limits** to avoid overwhelming your connection

### **Authentication**

- For **password-protected sites**: Use HTTP authentication
- For **login-required sites**: Export cookies from your browser and use cookie file support
- **YouTube/Social Media**: Use cookie files for best compatibility

### **Storage Management**

- Choose **fast storage** (SSD) for download directory when possible
- Ensure **sufficient disk space** before starting large downloads
- Use **appropriate file allocation** method for your storage type

## Troubleshooting

### Common Issues

#### **"aria2c not found" Error**

- The application will automatically download aria2c on first run
- Ensure you have internet connection during initial setup
- Check that your antivirus isn't blocking the download

#### **Downloads Not Starting**

- Verify the URL is correct and accessible
- Check if the site requires authentication
- Try using cookie files for login-required sites

#### **FTP Downloads**

- The GUI currently only supports anonymous FTP (no username/password required).
- For authenticated FTP servers, you can configure the credentials directly in the aria2 configuration file.
- Most modern file sharing uses HTTPS rather than FTP.

#### **Slow Download Speeds**

- Check your internet connection
- Adjust concurrent download limits
- Remove speed limits if set too low
- Try different file allocation methods

#### **Connection Errors**

- Ensure aria2c process is running (automatic)
- Check firewall settings
- Restart the application if needed

### Getting Help

If you encounter issues:

1. Check the console output for error messages
2. Verify your internet connection
3. Try restarting the application
4. Check that URLs are accessible in your browser

## System Requirements

### Minimum Requirements

- **OS**: Windows 7+, macOS 10.12+, or Linux with GUI
- **Python**: 3.8 or higher
- **RAM**: 256 MB available memory
- **Storage**: 50 MB for application + download space
- **Network**: Internet connection for downloads

### Recommended Requirements

- **OS**: Windows 10+, macOS 10.15+, or modern Linux distribution
- **Python**: 3.9 or higher
- **RAM**: 512 MB available memory
- **Storage**: SSD with sufficient space for downloads
- **Network**: Broadband internet connection

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- Built on top of [aria2](https://aria2.github.io/), the excellent command-line download utility
- Uses Python's tkinter for the graphical interface
- Designed for simplicity and ease of use

---

**Advanced Aria2 GUI** - Simple, powerful, and reliable download management.
