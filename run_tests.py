"""Run the regression suite without exporting telemetry to Langfuse."""
import os
os.environ['LANGFUSE_TRACING_ENABLED'] = 'false'
import unittest

if __name__ == '__main__':
    suite = unittest.defaultTestLoader.discover('tests')
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    raise SystemExit(not result.wasSuccessful())
