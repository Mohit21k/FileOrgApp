import os
import shutil
import time
import gc
import yaml
from pathlib import Path
from utils.helpers import get_file_hash, extract_text
from utils.notifications import notify_mac
from classifier.ai_classifier import AIClassifier
from db.history import HistoryDB

class FileMover:
    def __init__(self, config: dict, db: HistoryDB, classifier: AIClassifier, confirmation_callback=None):
        self.config = config
        self.db = db
        self.classifier = classifier
        self.confirmation_callback = confirmation_callback
        self.categories_map = config.get("categories", {})
        self.ask_before_move = config.get("system", {}).get("ask_before_move", False)
        
        # Ensure category directories exist
        for cat_name, path_str in self.categories_map.items():
            expanded_path = os.path.expanduser(path_str)
            os.makedirs(expanded_path, exist_ok=True)
            self.categories_map[cat_name] = expanded_path

    def _get_unique_filename(self, dest_dir: str, filename: str) -> str:
        """Appends a counter to the filename if the destination file already exists."""
        base, ext = os.path.splitext(filename)
        counter = 1
        new_filename = filename
        while os.path.exists(os.path.join(dest_dir, new_filename)):
            new_filename = f"{base}_{counter}{ext}"
            counter += 1
        return new_filename

    def add_category(self, name: str, path: str):
        """Adds a new category to the config and categories_map."""
        if name in self.categories_map and self.categories_map[name] == path:
            return
            
        print(f"Adding/Updating category: {name} -> {path}")
        self.categories_map[name] = path
        
        if name not in self.classifier.categories:
            self.classifier.categories.append(name)
            
        script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        config_path = os.path.join(script_dir, "config/config.yaml")
        try:
            with open(config_path, 'r') as f:
                current_config = yaml.safe_load(f)
            
            if 'categories' not in current_config:
                current_config['categories'] = {}
                
            home = os.path.expanduser("~")
            portable_path = path.replace(home, "~") if path.startswith(home) else path
            current_config['categories'][name] = portable_path
            
            with open(config_path, 'w') as f:
                yaml.dump(current_config, f, default_flow_style=False)
        except Exception as e:
            print(f"Failed to update config file: {e}")

    def process_file(self, filepath: str):
        """Main flow with optimizations for memory and stabilization."""
        if not os.path.exists(filepath):
            return

        # Optimization: More frequent but shorter stabilization check
        last_size = -1
        stable_count = 0
        for _ in range(30): # Up to 15 seconds
            try:
                current_size = os.path.getsize(filepath)
                if current_size == last_size and current_size > 0:
                    stable_count += 1
                else:
                    stable_count = 0
                
                if stable_count >= 3: # Stable for 1.5 seconds
                    break
                last_size = current_size
            except:
                pass
            time.sleep(0.5)

        if not os.path.exists(filepath):
            return

        filename = os.path.basename(filepath)
        
        # 1. Hashing and duplicate check
        file_hash = get_file_hash(filepath)
        if self.db.hash_exists(file_hash):
            print(f"[{filename}] Duplicate file detected. Skipping.")
            return

        # 2. Extract content (Lazy loaded)
        print(f"[{filename}] Extracting content...")
        content_snippet = extract_text(filepath)
        
        # 3. Classify
        examples = self.db.get_training_examples(limit=5)
        category = self.classifier.classify(filename, content_snippet, examples=examples)
        print(f"[{filename}] Predicted: {category}")

        # 4. Confirmation
        if self.ask_before_move and self.confirmation_callback:
             confirmed_res = self.confirmation_callback(filename, category)
             if confirmed_res is None:
                 print(f"[{filename}] Skipped.")
                 return
             
             if isinstance(confirmed_res, dict):
                 category = confirmed_res['name']
                 self.add_category(category, confirmed_res['path'])
             else:
                 category = confirmed_res

        # 5. Move
        dest_dir = self.categories_map.get(category, self.categories_map.get("Misc"))
        if not dest_dir:
            dest_dir = os.path.expanduser("~/Documents/Misc")
            os.makedirs(dest_dir, exist_ok=True)

        new_filename = self._get_unique_filename(dest_dir, filename)
        dest_path = os.path.join(dest_dir, new_filename)

        try:
            shutil.move(filepath, dest_path)
            print(f"[{filename}] Moved to {category}")
            
            # 6. Log & Learn
            self.db.log_move(new_filename, filepath, dest_path, category, file_hash)
            self.db.add_training_example(filename, content_snippet, category)
            notify_mac("AI File Organizer", f"Sorted '{new_filename}' to {category}")

        except Exception as e:
            print(f"[{filename}] Error: {e}")
            
        finally:
            # Aggressive cleanup for battery/memory
            content_snippet = None
            gc.collect()
            print(f"[{filename}] Cleanup complete.")

    def undo_last_move(self) -> str:
        record = self.db.get_latest_move()
        if not record: return "No previous move found."
        dest_path, src_path = record["destination_path"], record["source_path"]
        if not os.path.exists(dest_path): return "File no longer exists."
        try:
            shutil.move(dest_path, src_path)
            self.db.delete_log(record["id"])
            notify_mac("AI File Organizer", f"Reverted '{record['filename']}'")
            return f"Restored {record['filename']}!"
        except Exception as e:
            return f"Failed: {e}"
