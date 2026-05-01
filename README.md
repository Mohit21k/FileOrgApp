# 🤖 AI File Organizer Desktop App for macOS

An intelligent, lightweight macOS Desktop Agent that continuously monitors your `Downloads` and other folders, automatically categorizing and moving files into structured directories using local AI (Ollama).

## ⚡ New & Advanced Features

- **100% Local & Private**: Relies entirely on your machine. Documents never leave your Mac.
- **Top Menu Bar UI**: A slick macOS Menu Bar integration (`🤖`) for manual sweeps or instant undos.
- **Dynamic Category Learning**: If the AI is wrong, select a new folder via the **Native Folder Picker**. The app automatically adds this new category to its brain and configuration.
- **Image OCR (Vision Capability)**: Uses Tesseract-OCR to scan text from images, receipts, and screenshots before categorization.
- **Thread-Safe Architecture**: Fully optimized for macOS threading, ensuring smooth UI interactions even while the background AI is running.
- **Extreme Battery & Memory Optimization**: 
    - **Lazy Loading**: Heavy libraries (PDF/OCR) are only loaded when needed.
    - **Ollama Management**: Models are unloaded from VRAM immediately after use (`keep_alive: 0`).
    - **Aggressive Cleanup**: Strategic garbage collection to keep background footprint minimal.
- **Reliable Download Handling**: Automatically detects finished browser downloads (including `.crdownload` transitions) and waits for file stabilization before processing.

---

## 🛠️ Prerequisites

1. **Python 3.9+**
2. **Ollama**: (https://ollama.com) configured and running.
   ```bash
   brew install ollama
   brew services start ollama
   ollama pull llama3
   ```

---

## 🚀 Installation & Setup

1. **Navigate to the directory:**
   ```bash
   cd ~/FileOrgApp
   ```

2. **Run the Automatic Installer:**
   ```bash
   chmod +x install.sh
   ./install.sh
   ```
   *What this does:* Creates a virtual environment, installs Tesseract-OCR, and sets up all dependencies.

3. **Configure Folders:**
   Open `config/config.yaml` to add more folders to monitor.

---

## 💻 Usage & Commands

**Launching the Application:**
Run the desktop interface starter script to place the `🤖` neatly in your Menu Bar:
```bash
./start_ui.sh
```

**Correcting the AI:**
When prompted, if you don't like the AI's suggestion, click **"Select Folder..."**. This opens a native macOS folder picker. Once you select a folder, the app will:
1. Move the file there.
2. Update your configuration so it remembers this folder as a category for next time!

**View the Agent Logs:**
To see exactly what the AI is thinking in real-time:
```bash
tail -f ~/FileOrgApp/logs/stdout.log
```

**Undo Actions:**
Accidentally moved a file? Just click **"Undo Last Action"** in the menu bar to restore it to its original location.
