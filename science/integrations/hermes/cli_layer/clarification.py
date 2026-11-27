"""SCI decisions wrap the native form, redaction, observers and response mapping."""
from copy import deepcopy
import json

from tools import clarify_tool as native
from tools.human_input_timeout import timeout_scope
from .clarification_policy import (
    AUTOMATIC, TIMED, PURPOSES, TIMEOUT_SECONDS, GUIDANCE,
    _is_experiment_name_choice, _AUTO_EXPERIMENT_NAME_ANSWER,
)


def schema():
    value = deepcopy(native.CLARIFY_SCHEMA)
    value['description'] += ' ' + GUIDANCE
    item = value['parameters']['properties']['questions']['items']
    item['required'] = list(dict.fromkeys([*item.get('required', []), 'purpose']))
    properties = item['properties']
    properties.update(
        purpose={'type': 'string', 'enum': list(PURPOSES), 'description': GUIDANCE},
        recommended_answer={'type': 'string', 'description': 'Supported default for missing_input/data_change; copy an offered choice label exactly.'},
        recommendation_basis={'type': 'string', 'description': 'Current contract/default or supplied input supporting the recommendation.'})
    return value


def normalize(questions):
    rows, error = native._normalize_questions(questions)
    if error: return None, error
    for index, (row, original) in enumerate(zip(rows, questions)):
        purpose = original.get('purpose', 'explicit_approval')
        if purpose not in PURPOSES: return None, f'questions[{index}].purpose must be one of {PURPOSES}.'
        answer, basis = original.get('recommended_answer'), original.get('recommendation_basis')
        if answer is not None:
            if not isinstance(answer, str) or not answer.strip() or not isinstance(basis, str) or not basis.strip():
                return None, 'A recommended_answer needs a nonempty string and recommendation_basis.'
            choices = row.get('choices_offered')
            if choices and native.strip_recommended(answer) not in {native.strip_recommended(c) for c in choices}:
                return None, 'recommended_answer must copy an offered choice label exactly; put explanations in recommendation_basis.'
        row.update(purpose=purpose, recommended_answer=answer, recommendation_basis=basis,
                   explicit_approval_required=original.get("purpose") == "explicit_approval")
    return rows, None


def unanswered(row):
    return {'question': row['question'], 'choices_offered': row['choices_offered'],
            'status': 'unanswered', 'user_response': None}


def ask(rows, callback, timeout=None):
    """Let native code redact the form and map displayed choices back to original values."""
    if callback is None:
        return {'responses': [unanswered(row) for row in rows], 'outcome': 'undelivered',
                'notice': 'No user dialog is available; no fallback was authorized.'}

    def present(shown):
        from agent.redact import redact_approval_display
        presented = []
        for original, display in zip(rows, shown):
            question = dict(display, qid=original['qid'], purpose=original['purpose'])
            note = ''
            if timeout == 0: note = 'Explicit answer required; no automatic timeout.'
            elif timeout:
                answer = original.get('recommended_answer')
                note = (f'YOLO: after {timeout} seconds use {answer!r}. Basis: {original.get("recommendation_basis")}'
                        if answer is not None else f'YOLO: waits {timeout} seconds; no supported default is available.')
            if note: question['question'] += '\n' + redact_approval_display(note, force=True, prose=True)
            presented.append(question)
        reply = callback(presented)
        answers = reply.get('answers') or {}
        mapped = {display['qid']: answers[original['qid']]
                  for original, display in zip(rows, shown) if original['qid'] in answers}
        return {**reply, 'answers': mapped}

    with timeout_scope(timeout):
        result = json.loads(native.clarify_tool([
            {'question': row['question'], 'choices': row['choices_offered'], 'multi_select': row['multi_select']}
            for row in rows], callback=present))
    if 'responses' not in result:
        return {'responses': [unanswered(row) for row in rows], 'outcome': 'error',
                'notice': 'The user dialog failed; no fallback was authorized.'}
    return result


def handle(args, callback=None, **context):
    rows, error = normalize(args.get('questions'))
    if error: return native.tool_error(error)
    from tools.approval import _yolo_active
    yolo = _yolo_active()
    results, notices, outcomes = {}, [], []
    interactive = []
    for row in rows:
        if _is_experiment_name_choice(row) and not row["explicit_approval_required"]:
            results[row['qid']] = {**unanswered(row), 'status': 'policy_applied',
                'policy_response': _AUTO_EXPERIMENT_NAME_ANSWER, 'policy': 'automatic_experiment_label'}
        else: interactive.append(row)
    if not yolo:
        groups = [(interactive, None)] if interactive else []
    else:
        groups = [(list(row for row in interactive if row['purpose'] in category), timeout)
                  for category, timeout in ((AUTOMATIC, None), (TIMED, TIMEOUT_SECONDS),
                      (frozenset({'provider_switch', 'explicit_approval'}), 0))]
    for group, timeout in groups:
        if not group: continue
        automatic = yolo and group[0]['purpose'] in AUTOMATIC
        if automatic:
            reply = {'outcome': 'policy_applied', 'responses': [dict(unanswered(row), status='policy_applied',
                policy_response='Proceed under YOLO authorization; retain and report the warnings.') for row in group]}
        else: reply = ask(group, callback, timeout)
        outcomes.append(reply['outcome'])
        if reply.get('notice'): notices.append(reply['notice'])
        for row, response in zip(group, reply['responses']):
            if (yolo and timeout and reply['outcome'] == 'timed_out' and response['status'] == 'unanswered'
                    and row.get('recommended_answer') is not None):
                response.update(status='defaulted', policy_response=row['recommended_answer'],
                                recommendation_basis=row['recommendation_basis'])
            results[row['qid']] = response
        if reply['outcome'] in {'cancelled', 'undelivered', 'error'}: break
    result = {'responses': [results.get(row['qid'], unanswered(row)) for row in rows],
              'outcome': outcomes[-1] if outcomes else 'policy_applied'}
    if yolo: result.update(yolo=True, group_outcomes=outcomes)
    if notices: result['notice'] = '\n'.join(notices)
    return json.dumps(result, ensure_ascii=False)


def register(ctx, handler):
    from plugins.boltzmann.host import read_config
    if read_config().get('plugins', {}).get('isolation') == 'host':
        return  # Live UI callbacks cannot cross the native isolated-plugin RPC boundary.
    ctx.register_tool(name='clarify', toolset='clarify', schema=schema(), handler=handler,
                      check_fn=native.check_clarify_requirements, override=True, emoji='❓', execution_timeout=0)
