import logging
import multiprocessing
from rich.logging import RichHandler
from rich.console import Console
from rich.theme import Theme

# Custom theme for the console
custom_theme = Theme({
    "info": "cyan",
    "warning": "yellow",
    "error": "bold red",
    "critical": "bold white on red",
    "debug": "dim white",
})

_log_queue = None

def setup_logging(level=logging.INFO, log_file=None):
    """
    Sets up logging for the main process and initializes the queue for multi-process logging.
    """
    global _log_queue
    
    # Use a Queue to handle logs from multiple processes
    _log_queue = multiprocessing.Queue()
    
    handlers = [RichHandler(rich_tracebacks=True, console=Console(theme=custom_theme))]
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
        handlers.append(file_handler)

    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=handlers
    )
    
    return _log_queue

def get_logger(name):
    """
    Returns a logger instance.
    """
    return logging.getLogger(name)

class QueueHandler(logging.Handler):
    """
    A simple logging handler that sends records to a queue.
    Used by child processes.
    """
    def __init__(self, queue):
        super().__init__()
        self.queue = queue

    def emit(self, record):
        try:
            self.queue.put_nowait(record)
        except Exception:
            self.handleError(record)

def worker_configurer(queue, level=logging.INFO):
    """
    Configures logging in a worker process to send logs to the main process via a queue.
    """
    h = QueueHandler(queue)
    root = logging.getLogger()
    root.addHandler(h)
    root.setLevel(level)

def log_listener_process(queue, level=logging.INFO, log_file=None):
    """
    The target for the listener process that pulls records from the queue and handles them.
    """
    # Configure the listener's own logging to output to console/file
    handlers = [RichHandler(rich_tracebacks=True, console=Console(theme=custom_theme))]
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
        handlers.append(file_handler)

    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=handlers
    )
    
    while True:
        try:
            record = queue.get()
            if record is None:  # Sentinel to stop
                break
            logger = logging.getLogger(record.name)
            logger.handle(record)
        except Exception:
            import sys, traceback
            print('Whoops! Problem:', file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
