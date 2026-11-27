"""YOLO may accept unchecked aspects, never invalid input or explicit approval gates."""
from plugins.boltzmann.contracts import ValidationReport
from plugins.boltzmann.preflight import decision


def test_partial_validation_follows_session_policy_and_preserves_explicit_false(science_home):
    from tools.approval import enable_session_yolo, disable_session_yolo
    from tools.approval_context import set_current_session_key, reset_current_session_key
    key = 'fixture-validation-yolo'
    enable_session_yolo(key)
    try:
        for session in (key, 'fixture-validation-normal', key):
            token = set_current_session_key(session)
            try:
                report = ValidationReport(warnings=['Chemistry check unavailable.'])
                result = decision(report, None)
                if session == key:
                    assert result is None
                    assert report.warnings == ['Chemistry check unavailable.']
                    assert any('YOLO' in message for message in report.info)
                else:
                    assert result['status'] == 'approval_required' and not report.info
                assert decision(ValidationReport(warnings=['Unchecked aspect.']), False)['status'] == 'approval_required'
            finally:
                reset_current_session_key(token)
    finally:
        disable_session_yolo(key)


def test_invalid_inputs_cannot_be_approved_by_yolo_or_explicit_true(science_home):
    from tools.approval import enable_session_yolo, disable_session_yolo
    from tools.approval_context import set_current_session_key, reset_current_session_key
    key = 'fixture-validation-invalid'
    enable_session_yolo(key)
    token = set_current_session_key(key)
    try:
        for approved in (None, False, True):
            result = decision(ValidationReport(errors=['Invalid required input.'], warnings=['Unchecked aspect.']), approved)
            assert result['status'] == 'not_started' and result['validation']['level'] == 'invalid'
    finally:
        reset_current_session_key(token)
        disable_session_yolo(key)
