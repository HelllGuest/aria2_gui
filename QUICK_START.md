# Quick Start Guide

**Advanced Aria2 GUI v1.0** by Anoop Kumar

## **Get Started in 3 Steps**

### 1. **Install Python** (if not already installed)
- Download from [python.org](https://python.org)
- Choose Python 3.9 or newer
- Make sure to check "Add Python to PATH" during installation

### 2. **Install Dependencies**
Open terminal/command prompt and run:
```bash
pip install -r requirements.txt
```

### 3. **Run the Application**
```bash
python main.py
```

**That's it!** The application will start and automatically set up aria2c if needed.

## **Download Something Right Away**

1. **Paste a URL** in the URL field (try: `https://httpbin.org/bytes/1024`)
2. **Click "Start Download"**
3. **Watch it download** in the table below

## **Quick Settings**

### **Speed Limits** (if needed)
- Go to **Advanced Settings** tab
- Set **Download Limit** (bytes/sec, 0 = unlimited)
- Example: `1048576` = 1 MB/s limit

### **Multiple Downloads**
- Set **Max Concurrent** to 3-5 for best performance
- Higher numbers may slow down individual downloads

### **Authentication** (for protected sites)
- Use **HTTP Authentication** for username/password sites
- Use **Cookie File** for sites requiring login (export from browser)

## **Common Use Cases**

### **Regular File Download**
1. Paste URL - Click "Start Download" - Done!

### **Torrent Download**
1. Click "Add Torrent" - Select .torrent file - Done!

### **YouTube/Social Media** (with login)
1. Export cookies from browser to a file
2. Set **Cookie File** in Advanced Settings
3. Paste video URL - Start Download

### **Batch Downloads**
1. Start first download
2. Paste second URL - Start Download
3. Repeat (up to your concurrent limit)

### **Managing Downloads**
**To Cancel Active Downloads:**
- Select downloads in the table
- Click **"Remove Selected"** (🔴 stops running downloads)

**To Clean Up Completed Downloads:**
- Select completed downloads in the table  
- Click **"Clear Selected"** (🟡 safe cleanup, won't stop active downloads)

**To Pause/Resume Downloads:**
- Select downloads and click **"Pause Selected"** or **"Resume Selected"**

## **Troubleshooting**

### **Application Won't Start**
- Make sure Python 3.8+ is installed
- Run: `pip install -r requirements.txt`
- Check for error messages in terminal

### **Downloads Fail**
- Verify URL works in browser
- Check if site needs login (use cookies)
- Try reducing concurrent downloads

### **Slow Downloads**
- Remove speed limits
- Reduce concurrent downloads to 2-3
- Check your internet connection

## **Pro Tips**

- **Bookmark frequently used URLs** in your browser
- **Use cookie files** for sites that require login
- **Set download directory** to a fast drive (SSD)
- **Monitor the downloads table** for progress and errors

---

**Need more help?** Check the full [README.md](README.md) for detailed instructions.