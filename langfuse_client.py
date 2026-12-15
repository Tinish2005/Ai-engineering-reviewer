"""Optional telemetry; missing credentials must not prevent static analysis."""
import os
import logging
from dotenv import load_dotenv

load_dotenv()
langfuse = None
if os.getenv('LANGFUSE_SECRET_KEY') and os.getenv('LANGFUSE_PUBLIC_KEY'):
    try:
        from langfuse import Langfuse
        langfuse = Langfuse(secret_key=os.environ['LANGFUSE_SECRET_KEY'],
                           public_key=os.environ['LANGFUSE_PUBLIC_KEY'],
                           host=os.getenv('LANGFUSE_HOST', 'https://cloud.langfuse.com'))
    except Exception as exc:
        logging.getLogger(__name__).warning('Langfuse initialization failed: %s', type(exc).__name__)
