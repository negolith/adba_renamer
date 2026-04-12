# adba_renamer Project Documentation

## 1. Project Overview
`adba_renamer` is a specialized file management tool designed to automate the process of hashing, identifying, and renaming anime files using metadata retrieved from AniDB via the `adba` (AniDB Abstracter) library. 

The application is built for single-machine use, featuring a robust multi-process architecture to ensure performance during heavy tasks like file hashing without compromising UI responsiveness.

## 2. System Architecture
The application follows a modular, process-separated architecture:

### A. Main Controller (Qt Tray App)
- **Role:** The primary entry point and lifecycle manager for all other components.
- **Technology:** PyQt6 or PySide6.
- **Responsibilities:**
    - Initializing and monitoring the Flask server and Worker processes.
    - Providing a system tray icon for quick access (Start/Stop/Quit).
    - Embedding a browser view to display the Flask-based configuration and status UI.
    - Displaying a real-time log viewer window formatted with `rich`.

### B. User Interface (Flask Web App)
- **Role:** Configuration and management dashboard.
- **Technology:** Flask.
- **Responsibilities:**
    - Managing system configuration (AniDB credentials, watch/output paths, naming templates).
    - Displaying a dashboard of current activity, pending queues, and historical results.
    - Providing a user-friendly way to manually trigger scans or resolve errors.

### C. Worker Engine (Multiprocessing)
- **Scanner:** Monitors specified folders for new files using `watchdog` or scheduled intervals.
- **Hasher:** Background process dedicated to calculating ED2K hashes (essential for AniDB identification). Uses unique process-specific temporary cache files to avoid `adba` cache race conditions.
- **Processor:** Interacts with the `adba` library to fetch metadata and performs the final file move/rename.
- **Renamer:** Moves/Renames files after verifying integrity via ED2K hash of the destination.

### D. Data & State
- **Storage:** SQLite database to track file states (Hashed, Matched, Renamed) and prevent redundant processing.
- **Config:** Persistent settings managed via the Web UI.

---

## 3. High-Level Data Flow
1. **Detection:** Scanner detects a new file in a "Watch Folder".
2. **Registration:** File is registered in the SQLite DB with a `PENDING` status.
3. **Hashing:** Hasher picks up the file, calculates the ED2K hash, and updates the DB to `HASHED`.
4. **Matching:** Processor uses the hash to query `adba` for anime/episode metadata.
5. **Action:** If a match is found, the Processor moves/renames the file to the "Output Destination" based on the user's template.
6. **Completion:** Database record is updated to `COMPLETED`. Errors (like "No Match Found") are logged and flagged for the user.

---

## 4. Key Constraints & Tech Decisions
- **Multiprocessing:** Required due to Python's GIL to ensure that long-running hashing tasks do not freeze the UI.
- **Independence:** The application must run independently of the rest of the system's Python environment. This means it cannot rely on extra libraries provided via `PYTHONPATH`; all dependencies must be bundled or managed internally.
- **Embedded Browser:** Using `QWebEngineView` allows us to build a rich, responsive UI with web technologies while maintaining a native desktop presence.
- **Rich Logging:** Centralized logging across all processes to provide a consistent and human-readable audit trail.
- **Dynamic Configuration:** The `RenamerWorker` reloads its renaming template from the configuration file before every file operation. This allows users to change naming conventions via the UI/config file and see immediate results without restarting the application processes.
