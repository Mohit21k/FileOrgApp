import argparse
import os
import yaml
import rumps
import threading
import queue
import subprocess
from pathlib import Path

from db.history import HistoryDB
from classifier.ai_classifier import AIClassifier
from organizer.file_mover import FileMover
from watcher.file_watcher import FolderWatcher

# Queue for proxying UI requests to the main thread
ui_queue = queue.Queue()

def load_config(config_path: str) -> dict:
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

def run_batch_existing(folders: list[str], file_mover: FileMover):
    """Processes existing files in the given directories once."""
    print("Running batch process on existing files...")
    for folder in folders:
        expanded_folder = os.path.expanduser(folder)
        if not os.path.exists(expanded_folder):
            continue
        print(f"Scanning {expanded_folder}")
        for item in os.listdir(expanded_folder):
             filepath = os.path.join(expanded_folder, item)
             if os.path.isfile(filepath):
                 file_mover.process_file(filepath)
    print("Batch processing complete.")

def open_folder_picker(prompt="Select a folder for this category"):
    """
    Triggers a native macOS folder picker using AppleScript.
    This is called from a background thread to avoid hanging the UI.
    """
    # Simple choose folder command often works best for background processes
    script = f'set theFolder to choose folder with prompt "{prompt}"\nPOSIX path of theFolder'
    try:
        print(f"DEBUG: Opening folder picker for prompt: {prompt}")
        res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        if res.returncode == 0:
            path = res.stdout.strip()
            if path:
                # Use the folder name as the category name
                name = os.path.basename(path.rstrip('/'))
                return {"name": name, "path": path}
        else:
            print(f"Folder picker cancelled or failed: {res.stderr}")
    except Exception as e:
        print(f"Error opening folder picker: {e}")
    return None

def show_confirmation_dialog_proxy(filename, predicted_category):
    """
    Proxies the confirmation dialog request to the main thread.
    """
    result_event = threading.Event()
    result_container = {"result": None}
    
    ui_queue.put({
        "filename": filename,
        "predicted_category": predicted_category,
        "event": result_event,
        "result": result_container
    })
    
    result_event.wait()
    res = result_container["result"]
    
    # If the user requested to pick a folder, handle it here in the background thread
    if res == "__OPEN_FOLDER_PICKER__":
        return open_folder_picker(f"Select the correct folder for '{filename}'")
        
    return res

def _actual_show_dialog(filename, predicted_category):
    """The actual rumps UI call, must be run on main thread."""
    try:
        response = rumps.alert(
            title="AI File Organizer",
            message=f"AI suggests moving '{filename}' to '{predicted_category}'.\n\nProceed?",
            ok="Yes",
            cancel="Skip",
            other="Select Folder..."
        )
        
        if response == 1: # OK/Yes
            return predicted_category
        elif response == -1: # Other/Select Folder...
            return "__OPEN_FOLDER_PICKER__"
    except Exception as e:
        print(f"Error showing dialog: {e}")
    return None

def main():
    parser = argparse.ArgumentParser(description="AI File Organizer Daemon")
    parser.add_argument('--config', default='config/config.yaml', help='Path to config file')
    parser.add_argument('--run-existing', action='store_true', help='Scan and organize existing files before starting watcher')
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(script_dir, args.config)
    
    if not os.path.exists(config_path):
        print(f"Error: Config file not found at {config_path}")
        return

    config = load_config(config_path)

    # Initialize Database
    db_path = config.get("system", {}).get("log_db_path", "history.db")
    if not os.path.isabs(db_path):
         db_path = os.path.join(script_dir, db_path)
    db = HistoryDB(db_path)

    # Initialize Classifier
    cfgs = config.get("classifier", {})
    categories = list(config.get("categories", {}).keys())
    classifier = AIClassifier(
        ollama_url=cfgs.get("ollama_url", "http://localhost:11434/api/generate"),
        model=cfgs.get("model", "llama3"),
        categories=categories
    )

    mover = FileMover(config, db, classifier, confirmation_callback=show_confirmation_dialog_proxy)
    folders_to_watch = config.get("watcher", {}).get("folders", [])

    # Setup Watcher
    watcher = FolderWatcher(folders_to_watch, mover)
    
    print("Starting AI File Organizer service...")
    watcher.start()

    if args.run_existing:
        threading.Thread(target=run_batch_existing, args=(folders_to_watch, mover), daemon=True).start()

    # Create the Menu Bar Application
    class FileOrganizerApp(rumps.App):
        def __init__(self):
            super(FileOrganizerApp, self).__init__("🤖")
            self.menu = ["Manual Sweep", "Undo Last Action"]
            
            # Timer to check for UI requests from background threads
            self.ui_timer = rumps.Timer(self.check_ui_queue, 1)
            self.ui_timer.start()

        def check_ui_queue(self, _):
            """Checks if any background thread requested a dialog."""
            try:
                request = ui_queue.get_nowait()
                res = _actual_show_dialog(request['filename'], request['predicted_category'])
                request['result']['result'] = res
                request['event'].set()
                ui_queue.task_done()
            except queue.Empty:
                pass

        @rumps.clicked("Manual Sweep")
        def manual_sweep(self, _):
            threading.Thread(target=run_batch_existing, args=(folders_to_watch, mover), daemon=True).start()
            rumps.notification("AI File Organizer", "Sweep Started", "Scanning folders manually...")

        @rumps.clicked("Undo Last Action")
        def undo(self, _):
            result = mover.undo_last_move()
            rumps.notification("AI File Organizer Undo", "Status", result)

    # Launch UI
    FileOrganizerApp().run()

if __name__ == "__main__":
    main()
