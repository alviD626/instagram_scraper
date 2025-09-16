import os
import logging
import time
import datetime

from logging.handlers import TimedRotatingFileHandler


class GMT6Formatter(logging.Formatter):
    converter = time.gmtime  # Use gmtime to get UTC time

    def formatTime(self, record, datefmt=None):
        # Convert to UTC time
        utc_time = datetime.datetime.fromtimestamp(record.created, datetime.timezone.utc)
        # Adjust to GMT+6
        gmt6_time = utc_time + datetime.timedelta(hours=6)
        if datefmt:
            return gmt6_time.strftime(datefmt)
        else:
            # Default format
            return gmt6_time.strftime("%Y-%m-%d %H:%M:%S")


# ✅ Ensure logs directory exists
# log_dir = os.path.join(os.path.dirname(__file__), "logs")  # ✅ logs/ path relative to this file

# Get the project root directory (3 levels up from utils folder)
project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
log_dir = os.path.join(project_root, "logs")
os.makedirs(log_dir, exist_ok=True)  # ✅ Create 'logs' dir if it doesn't exist

# ✅ Updated to use the dynamic, safe path
log_file = os.path.join(log_dir, "insta-scrap-efk.log")

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

handler = TimedRotatingFileHandler(filename=log_file, when="midnight", backupCount=5)
handler.setLevel(logging.INFO)

# Set the log format
log_format = "%(asctime)s - %(levelname)s - %(module)s - %(message)s"
formatter = logging.Formatter(log_format)
handler.setFormatter(formatter)

formatter = GMT6Formatter(datefmt="%Y-%m-%d %H:%M:%S")
handler.setFormatter(formatter)


logger.addHandler(handler)

logging.captureWarnings(True)
