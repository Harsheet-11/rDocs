import logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')

# Configure basic logging level and format
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')


logging.debug("This is a debug message")
logging.info("This is an info message")
logging.warning("This is a warning message")
