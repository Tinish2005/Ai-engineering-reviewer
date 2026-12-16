"""Best-effort request tracing across the Flask / MCP stdio boundary."""
from contextlib import ExitStack, contextmanager
from functools import wraps
import re


def _client():
    try:
        from langfuse_client import langfuse
        return langfuse
    except Exception:
        return None


def valid_context(value):
    if not isinstance(value, dict):
        return None
    t, p = value.get('trace_id'), value.get('parent_span_id')
    if (isinstance(t, str) and re.fullmatch('[0-9a-f]{32}', t) and int(t, 16)
            and isinstance(p, str) and re.fullmatch('[0-9a-f]{16}', p) and int(p, 16)):
        return {'trace_id': t, 'parent_span_id': p}
    return None


def current_context():
    try:
        client = _client()
        return valid_context({'trace_id': client.get_current_trace_id(),
                              'parent_span_id': client.get_current_observation_id()})
    except Exception:
        return None


def tool_meta():
    ctx = current_context()
    return {'reviewer_trace_context': ctx} if ctx else None


def incoming_context(mcp):
    try:
        meta = mcp.get_context().request_context.meta
        if meta is None:
            return None
        if not isinstance(meta, dict):
            meta = meta.model_dump()
        return valid_context(meta.get('reviewer_trace_context'))
    except Exception:
        return None


def update(span, **fields):
    try:
        if span is not None:
            span.update(**fields)
    except Exception:
        pass


@contextmanager
def observation(name, parent=None):
    stack = ExitStack()
    span = None
    try:
        client = _client()
        if client is not None:
            kwargs = {'name': name, 'as_type': 'span', 'input': {'operation': name}}
            if parent:
                kwargs['trace_context'] = parent
            span = stack.enter_context(client.start_as_current_observation(**kwargs))
    except Exception:
        pass
    try:
        yield span
    finally:
        try:
            stack.close()
        except Exception:
            pass


def trace_http(name):
    def decorate(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            with observation(name) as span:
                try:
                    result = fn(*args, **kwargs)
                except Exception:
                    update(span, level='ERROR', status_message='request_failed', output={'status': 'failed'})
                    raise
                # Never export response bodies (they contain source code).
                try:
                    from flask import make_response
                    response = make_response(result)
                    status = response.status_code
                    summary = {'http_status': status, 'status': 'complete' if status < 400 else 'failed'}
                    data = response.get_json(silent=True)
                    if isinstance(data, dict) and data.get('type') == 'refactor_assessment':
                        for key in ('original_score', 'refactored_score', 'score_delta'):
                            if type(data.get(key)) is int:
                                summary[key] = data[key]
                        val = data.get('validation') or {}
                        if val.get('status') in ('static_checks_passed','static_checks_failed','no_changes','partial_static_checks'):
                            summary['validation_status'] = val['status']
                        regen = val.get('regeneration') or {}
                        if type(regen.get('attempted')) is bool:
                            summary['regeneration_attempted'] = regen['attempted']
                    update(span, output=summary, **({'level': 'ERROR', 'status_message': 'request_failed'} if status >= 400 else {}))
                except Exception:
                    pass
                return result
        return wrapped
    return decorate


def trace_tool(mcp, name):
    def decorate(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            with observation(name, incoming_context(mcp)) as span:
                try:
                    result = fn(*args, **kwargs)
                except Exception:
                    update(span, level='ERROR', status_message='tool_failed', output={'status': 'failed'})
                    raise
                failed = isinstance(result, dict) and result.get('type') == 'generation_unavailable'
                update(span, output={'status': 'generation_unavailable' if failed else 'complete'},
                       **({'level': 'ERROR', 'status_message': 'generation_unavailable'} if failed else {}))
                return result
        return wrapped
    return decorate
