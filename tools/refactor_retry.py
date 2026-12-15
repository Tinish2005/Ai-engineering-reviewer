"""At most one validation-feedback regeneration; never execute source.
Keep the first candidate if the second fails or generation is unavailable.
"""
import logging
from .refactor_validation import validate_refactor


def _quota(review):
    return any(c.get('type') == 'ai_summary' and c.get('reason') == 'quota_exhausted' for c in review.get('components', []))


def retry_if_needed(call_tool, original, before, candidate, after, validation):
    result = dict(validation)
    result['regeneration'] = {'attempted': False, 'outcome': 'not_needed'}
    if validation['status'] != 'static_checks_failed':
        return candidate, after, result
    # No automatic regeneration when quota was exhausted in either review.
    if _quota(before) or _quota(after):
        result['regeneration']['outcome'] = 'quota_exhausted'
        return candidate, after, result
    failures = [f"{c['name']}: {c['detail']}" for c in validation['checks'] if c['status'] == 'fail']
    if not failures:
        return candidate, after, result
    result['regeneration'] = {'attempted': True, 'outcome': 'candidate_retained'}
    try:
        generated = call_tool('generate_refactored_code', {'code': original, 'feedback': '\n'.join(failures)[:4000]})
        if isinstance(generated, dict):
            if generated.get('type') == 'generation_unavailable':
                result['regeneration']['outcome'] = 'quota_exhausted' if generated.get('reason') == 'quota_exhausted' else 'generation_unavailable'
                return candidate, after, result
            generated = generated.get('code') if generated.get('type') == 'generated_code' else None
        if not isinstance(generated, str) or not generated.strip() or generated.strip() == candidate.strip():
            result['regeneration']['outcome'] = 'no_new_candidate'
            return candidate, after, result
        new_review = call_tool('full_review', {'code': generated})
        new_validation = validate_refactor(original, generated, before, new_review)
        if new_validation['status'] in ('static_checks_passed', 'partial_static_checks'):
            new_validation['regeneration'] = {'attempted': True, 'outcome': 'replacement_passed_static_assessment'}
            return generated, new_review, new_validation
        result['regeneration']['outcome'] = 'replacement_failed_static_assessment'
    except Exception as exc:
        logging.getLogger(__name__).warning('Validation-feedback regeneration failed: %s', type(exc).__name__)
        result['regeneration']['outcome'] = 'regeneration_unavailable'
    return candidate, after, result
