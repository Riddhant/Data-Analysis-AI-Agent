import os
import time
import logging
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from dotenv import load_dotenv
from clean import clean_file

load_dotenv()

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "outputs")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FileHandler(FileSystemEventHandler):
    """Watches the uploads folder and auto-cleans new files."""

    def on_created(self, event):
        if event.is_directory:
            return

        file_path = event.src_path
        ext = os.path.splitext(file_path)[1].lower()

        if ext not in ['.csv', '.xlsx', '.xls']:
            logger.warning(f"Skipped unsupported file: {file_path}")
            return

        # Small delay to ensure file is fully written
        time.sleep(1)

        try:
            logger.info(f"📂 New file detected: {file_path}")
            output_path = clean_file(file_path, OUTPUT_DIR)
            logger.info(f"✅ Cleaned file saved to: {output_path}")
        except Exception as e:
            logger.error(f"❌ Failed to clean {file_path}: {e}")


def main():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    event_handler = FileHandler()
    observer = Observer()
    observer.schedule(event_handler, path=UPLOAD_DIR, recursive=False)
    observer.start()

    logger.info(f"👀 Watching folder: {UPLOAD_DIR}")
    logger.info("Press Ctrl+C to stop.")

    try:
        while True:
            time.sleep(2)
    except KeyboardInterrupt:
        observer.stop()
        logger.info("🛑 Watcher stopped.")

    observer.join()


if __name__ == "__main__":
    main()
