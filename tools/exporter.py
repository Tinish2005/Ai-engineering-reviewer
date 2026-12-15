"""Versioned, in-memory exports; no shared files or source execution."""
import json
import re
from datetime import datetime, timezone

FORMATS = {'json': ('application/json', 'json'), 'markdown': ('text/markdown', 'md'), 'pdf': ('application/pdf', 'pdf')}


def envelope(result, metadata=None):
    if not isinstance(result, dict) or result.get('type') not in ('review', 'refactor_assessment'):
        raise ValueError('Expected a review or refactor assessment.')
    reviews = [result] if result['type'] == 'review' else [result.get('original_review'), result.get('refactored_review')]
    for review in reviews:
        if not isinstance(review, dict) or review.get('type') != 'review' or not isinstance(review.get('components'), list):
            raise ValueError('Invalid review components.')
        if not all(isinstance(c, dict) for c in review['components']):
            raise ValueError('Invalid review component.')
    if result['type'] == 'refactor_assessment' and not isinstance(result.get('validation'), dict):
        raise ValueError('Missing validation assessment.')
    return {'schema_version': '1.0', 'exported_at': datetime.now(timezone.utc).isoformat(), 'metadata': metadata or {}, 'result': result}


def export_json(result, metadata=None):
    return json.dumps(envelope(result, metadata), ensure_ascii=False, allow_nan=False, indent=2).encode('utf-8')


def label(key):
    return str(key).replace('_', ' ').capitalize()


def scalar(value):
    if value is None: return 'Not available'
    if isinstance(value, bool): return 'Yes' if value else 'No'
    return str(value)


def report_blocks(result, metadata=None):
    """Shared report structure for human-readable formats; preserve all findings."""
    doc = envelope(result, metadata)
    yield 'title', 'AI Engineering Reviewer | ' + ('Refactor assessment' if result['type'] == 'refactor_assessment' else 'Engineering review')
    yield 'text', 'Exported: ' + doc['exported_at']
    yield 'text', 'Schema version: ' + doc['schema_version']
    def fields(value, prefix=''):
        if isinstance(value, dict):
            for key, item in value.items():
                name = prefix + label(key)
                if isinstance(item, (dict, list)):
                    yield 'subheading', name
                    yield from fields(item)
                else:
                    yield 'text', name + ': ' + scalar(item)
        elif isinstance(value, list):
            if not value: yield 'text', 'None reported'
            for i, item in enumerate(value, 1):
                if isinstance(item, (dict, list)):
                    yield 'subheading', f'Item {i}'
                    yield from fields(item)
                else: yield 'text', scalar(item)
        else: yield 'text', scalar(value)
    def review_blocks(review):
        yield from fields({k:v for k,v in review.items() if k not in ('components','type')})
        for c in review['components']:
            yield 'heading', scalar(c.get('title', c.get('type', 'Section')))
            yield from fields({k:v for k,v in c.items() if k not in ('title','type')})
    if metadata: yield from fields(metadata)
    if result['type'] == 'review':
        yield from review_blocks(result)
    else:
        yield 'heading', 'Refactor comparison and validation'
        yield 'text', 'Behavior preservation is not verified by static checks.'
        yield from fields({k:v for k,v in result.items() if k not in ('type','original_review','refactored_review','original_code','refactored_code')})
        for name in ('original','refactored'):
            yield 'heading', label(name) + ' review'
            yield from review_blocks(result[name+'_review'])
            yield 'heading', label(name) + ' code'
            yield 'code', scalar(result.get(name+'_code'))


def export_markdown(result, metadata=None):
    lines = []
    def escape(s):
        return re.sub(r'([\\`*_{}\[\]<>#|!~$])', r'\\\1', s).replace('\n', '  \n')
    for kind, text in report_blocks(result, metadata):
        if kind == 'code':
            fence = '`' * max(3, 1 + max((len(m) for m in re.findall(r'`+', text)), default=0))
            lines.append(f'{fence}\n{text}\n{fence}')
        else:
            lines.append({'title':'# ', 'heading':'## ', 'subheading':'### '}.get(kind, '') + escape(text))
    return ('\n\n'.join(lines) + '\n').encode('utf-8')
