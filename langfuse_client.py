"""Optional telemetry; missing credentials must not prevent static analysis."""
import os
import logging
import sys
from dotenv import load_dotenv

load_dotenv()
langfuse = None
def tracing_allowed():
    # Explicit opt-out and protection for the project's standard unittest command.
    if os.getenv('LANGFUSE_TRACING_ENABLED', 'true').strip().lower() in ('false', '0', 'no', 'off'):
        return False
    argv = getattr(sys, 'orig_argv', sys.argv)
    if any(argv[i] == '-m' and argv[i+1] in ('unittest', 'pytest') for i in range(len(argv)-1)):
        return False
    return True


if tracing_allowed() and os.getenv('LANGFUSE_SECRET_KEY') and os.getenv('LANGFUSE_PUBLIC_KEY'):
    try:
        from langfuse import Langfuse
        langfuse = Langfuse(secret_key=os.environ['LANGFUSE_SECRET_KEY'],
                           public_key=os.environ['LANGFUSE_PUBLIC_KEY'],
                           host=os.getenv('LANGFUSE_HOST', 'https://cloud.langfuse.com'),
                           environment=os.getenv('LANGFUSE_TRACING_ENVIRONMENT') or
                           ('production' if os.getenv('RENDER') == 'true' else 'local'))
    except Exception as exc:
        logging.getLogger(__name__).warning('Langfuse initialization failed: %s', type(exc).__name__)
