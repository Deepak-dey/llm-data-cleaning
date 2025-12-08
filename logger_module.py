import logging
from datetime import datetime
import json
import os

#setup centralized logging
LOG_FILE = "pipline.log"


logging.basicConfig(
    filename = LOG_FILE,
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


#In-memory structured log for dataet actions
ACTION_LOG_FILE = "action_log.json"
action_log = []


def log_action(action:str, details:str):
    """Log dataset cleaning/transformation action"""
    entry = {
        "timestamp":datetime.now().isoformat(),
        "action":action,
        "details":details
    }
    
    action_log.append(entry)
    logging.info(f"ACTION:{action} - DETAILS: {details}")
    _save_action_log()
    
def handle_error(error:Exception, step:str = "Unknown"):
    "Log and retrun error in structred format"
    err_msg = {
        "timestamp":datetime.now().isoformat(),
        "status":"error",
        "step":step,
        "error":str(error)
    }
    logging.error(f"[{step}] {type(error).__name__}: {str(error)}")
    entry = {
        "timestamp":datetime.now().isoformat(),
        "action":"error",
        "details":str(error)
    }
    action_log.append(entry)
    _save_action_log()
    return err_msg

def _save_action_log():
    """Save action log presently to json"""
    try:
        with open(ACTION_LOG_FILE,"w") as f:
            json.dump(action_log, f, indent=4)
    except Exception as e:
        logging.error(f"Failed to save action log: {str(e)}")
        
def get_action_log():
    """Retrieve full action log"""
    if os.path.exists(ACTION_LOG_FILE):
        with open(ACTION_LOG_FILE,"r") as f:
            return json.load(f)
    return []