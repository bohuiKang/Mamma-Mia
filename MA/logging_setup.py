import logging

def setup_logging(level=logging.INFO):
    """
    Setup logging configuration.
    This should be called only once from the main entry point.
    """
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
