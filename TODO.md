# TODO: adba_renamer Implementation Roadmap

## Phase 1: Foundation (Current Focus)
- [x] Set up `rich`-based logging for multi-process environments.
- [x] Implement configuration management (YAML/JSON).
- [x] Define and implement the SQLite database schema.
- [x] Organize project structure (created `tests/` directory).

## Phase 2: The Core "Workers" (Multiprocessing)
- [x] Implement the ED2K Hasher (CPU-bound worker).
- [x] Implement the Scanner (Watchdog or scheduled scan).
- [x] Develop the metadata abstraction layer for the `adba` library.
- [x] Implement the file movement and renaming logic (Robust copy-verify-delete with hash check).
- [x] Refine Renamer default template and formatting based on `adba` CLI output.
- [x] Support for user-defined renaming templates via configuration.
- [x] Dynamic template reloading for long-term execution without restart.
- [x] Verification tests for all workers (Hasher, Scanner, Renamer, Dynamic Reload).
- [ ] Fine-tune the Renamer:
    - [ ] Implement field post-processing (e.g., versioned episodes, case normalization).
    - [ ] Better handling of special characters (AniDB-specific sanitization).
    - [ ] Implement retry logic for failed move operations.

## Phase 3: Web-Based Management (Flask)
- [ ] Set up the Flask server structure.
- [ ] Create API endpoints for configuration and job status.
- [ ] Build the web dashboard and settings page.
- [ ] Implement manual scan/re-hash triggers.

## Phase 4: Native Desktop Shell (PyQt/PySide)
- [ ] Create the System Tray icon and context menu.
- [ ] Implement the process manager to control Flask and Workers.
- [ ] Add the embedded `QWebEngineView` to host the web interface.
- [ ] Integrate a real-time log viewer using `rich`.

## Phase 5: Integration & Polishing
- [ ] End-to-end testing (Watch Folder -> Hashing -> Metadata -> Move).
- [ ] Error handling and notification improvements.
- [ ] Documentation for installation and use.
