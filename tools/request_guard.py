"""Input validation and CORS configuration; no application request quotas."""

def validate_code(data, max_chars=30000):
    if not isinstance(data, dict) or not isinstance(data.get('code'), str):
        raise ValueError('Provide code as a JSON string.')
    code = data['code']
    if not code.strip():
        raise ValueError('Empty code submitted.')
    if len(code) > max_chars:
        raise OverflowError('Code exceeds 30,000 characters.')
    return code


def allowed_origins(value):
    return [x.strip() for x in value.split(',') if x.strip() and x.strip() != '*']
