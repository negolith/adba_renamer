import multiprocessing
import time
import sys
import os

# Add src to sys.path to allow importing from common
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from common.logger import setup_logging, get_logger, worker_configurer, log_listener_process

def worker_task(queue, worker_id):
    # Configure logging for this worker
    worker_configurer(queue)
    logger = get_logger(f"Worker-{worker_id}")
    
    logger.info(f"Worker {worker_id} started")
    time.sleep(1)
    logger.warning(f"Worker {worker_id} is doing something important")
    time.sleep(1)
    if worker_id % 2 == 0:
        logger.error(f"Worker {worker_id} encountered a simulated error")
    logger.info(f"Worker {worker_id} finished")

if __name__ == "__main__":
    # Setup logging in the main process
    log_queue = setup_logging()
    logger = get_logger("MainProcess")
    
    logger.info("Starting logging test")
    
    # Start the log listener process
    # Note: in a real app, we might want to manage this more carefully
    listener = multiprocessing.Process(target=log_listener_process, args=(log_queue,))
    listener.start()
    
    # Create some worker processes
    workers = []
    for i in range(3):
        p = multiprocessing.Process(target=worker_task, args=(log_queue, i))
        workers.append(p)
        p.start()
        
    for p in workers:
        p.join()
        
    logger.info("All workers finished")
    
    # Stop the listener
    log_queue.put(None)
    listener.join()
    logger.info("Logging test complete")
