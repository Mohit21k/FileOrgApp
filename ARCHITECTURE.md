# 🏗️ AI File Organizer Architecture

Below is the updated system architecture mapping out how the components interact in your macOS environment, including the new thread-safe UI proxy and dynamic folder selection.

```mermaid
flowchart TD
    %% Define User Inputs
    subgraph macOS Environment
        DownloadsFolder[📂 ~/Downloads]
        MenuBarUI([🤖 Menu Bar App])
        FolderPicker[[📁 macOS Folder Picker]]
    end

    %% Watcher and Triggers
    subgraph Triggers
        Watchdog(Watchdog Daemon) -->|Monitors| DownloadsFolder
        Watchdog -->|on_moved| DownloadComplete[Download Finished]
        MenuBarUI -->|Triggers| ManualSweep(Batch Process)
        MenuBarUI -->|Triggers| UndoAction(Undo Function)
    end

    %% Core Application Engine
    subgraph Main Processing Engine
        FileMover{File Mover Orchestrator}
        UIProxy{Thread-Safe UI Queue}
        
        DownloadComplete --> FileMover
        ManualSweep --> FileMover
        
        subgraph Text Extraction [Lazy Loaded]
            FileMover -->|Extract| DetectType{File Type?}
            DetectType -- PDF --> PyPDF[PyPDF Extractor]
            DetectType -- Image --> Tesseract[Tesseract OCR]
            DetectType -- TXT/CSV --> RawText[Raw Text Extractor]
        end
    end
    
    %% AI Integration
    subgraph AI Intelligence
        Ollama((🧠 Ollama))
        PyPDF -->|Context| Ollama
        Tesseract -->|OCR String| Ollama
        RawText -->|Context| Ollama
    end
    Ollama -->|JSON Category| FileMover

    %% Interaction Flow
    FileMover -->|Request Dialog| UIProxy
    UIProxy -->|Main Thread Alert| MenuBarUI
    MenuBarUI -->|Wrong Category| FolderPicker
    FolderPicker -->|New Path| FileMover
    FileMover -->|Update Config| YAML[(config.yaml)]

    %% Destination Actions
    subgraph Output Destinations
        Shutil[Shutil Mover]
        SQLite[(SQLite Audit DB)]
        Notifications[[macOS Push Notification]]
    end

    FileMover -->|Action| Shutil
    FileMover -->|Log Move| SQLite
    Shutil -->|Sends to category| TargetFolder[📂 ~/Documents/Category]
    Shutil --> Notifications
    
    %% Undo Flow
    UndoAction --> SQLite
    SQLite -.->|Fetch last location| Shutil
    Shutil -.->|Restore| DownloadsFolder
```

## Key Architectural Updates

### 1. Thread-Safe UI Proxy
Because macOS restricts UI elements (like alerts) to the **Main Thread**, the background File Watcher cannot show dialogs directly. I implemented a **Queue-based Proxy**:
- The background thread pushes a request to the `UIProxy`.
- The Main Thread (Menu Bar App) polls this queue and triggers the native `rumps.alert`.
- This prevents the application from crashing due to threading violations.

### 2. Dynamic Folder Selection
If the AI classification is incorrect, the user can trigger a **Native macOS Folder Picker**. This runs in a background thread to ensure the Menu Bar interface remains responsive (no beachballing).

### 3. Dynamic Category Learning
When a new folder is selected via the picker:
- The path is automatically added to `config.yaml`.
- The in-memory category map is updated.
- The AI is "taught" the new category for future predictions.

### 4. Performance Optimizations
- **Lazy Loading**: Heavy libraries (PDF/OCR) are only loaded into RAM during active processing.
- **Aggressive GC**: Explicit garbage collection runs after every move.
- **Ollama Management**: `keep_alive: 0` ensures the AI model unloads from VRAM immediately after use.
