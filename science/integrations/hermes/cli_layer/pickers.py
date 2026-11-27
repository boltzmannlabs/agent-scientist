"""Shared SCI pickers over native modal ownership and keyboard dispatch."""

from .picker_panels import PickerPanelsMixin
from .command_visibility import CommandVisibilityMixin


def bind_keys(cli, bindings):
    from prompt_toolkit.filters import Condition

    @bindings.add('escape', eager=True, filter=Condition(
        lambda: bool(getattr(cli, '_clarify_state', None))))
    def cancel(event):
        cli._clarify_state['response_queue'].put(None)
        cli._clarify_teardown()
        event.app.current_buffer.reset()
        event.app.invalidate()


class PickerMixin(CommandVisibilityMixin, PickerPanelsMixin):
    def _open_model_picker(self, providers, current_model, current_provider,
                           user_provs=None, custom_provs=None):
        from plugins.boltzmann.auth import available
        from plugins.boltzmann.model_endpoints import PROVIDER_NAMES

        if any(row.get('slug') in PROVIDER_NAMES for row in providers) and not available():
            providers = [
                {**row, 'sci_boltzmann_login': True} if row.get('slug') in PROVIDER_NAMES else row
                for row in providers
            ]
        super()._open_model_picker(providers, current_model, current_provider,
                                   user_provs=user_provs, custom_provs=custom_provs)

    def _handle_model_picker_selection(self, persist_global=False):
        state = self._model_picker_state
        if state and state.get('stage') == 'provider':
            rows = state['providers']
            selected = state.get('selected', 0)
            if 0 <= selected < len(rows) and rows[selected].get('sci_boltzmann_login'):
                self._close_model_picker()
                # Run the existing masked login from the command loop, outside the key handler.
                self._pending_input.put('/boltzmann_login')
                return
        return super()._handle_model_picker_selection(persist_global=persist_global)

    def _tui_build_input_area(self):
        from .command_completion import configure_command_completion
        return configure_command_completion(super()._tui_build_input_area(), self)

    def _get_clarify_display_fragments(self):
        from .question_panel import render_questions
        return render_questions(self)

    def _clarify_batch_set_active(self, state, index):
        super()._clarify_batch_set_active(state, index)
        # These SCI form fields predate their support in the pinned native UI.
        entry = state['questions'][state['active']]
        state['allow_other'] = entry.get('allow_other', True)
        state['numbered_choices'] = entry.get('numbered_choices', True)
        if not state['allow_other'] and state['selected'] >= len(state['choices']):
            state['selected'] = 0
        if not state['allow_other'] and state['multi_select']:
            state['selected_indices'].discard(len(state['choices']))

    def _tui_clarify_down(self, event):
        state = self._clarify_state
        if (state
                and not state.get('allow_other', True)):
            state['selected'] = min(max(0, len(state['choices']) - 1), state['selected'] + 1)
            event.app.invalidate()
            return
        return super()._tui_clarify_down(event)

    def _tui_make_clarify_number_handler(self, index):
        native = super()._tui_make_clarify_number_handler(index)

        def handler(event):
            state = self._clarify_state
            if (state
                    and not state.get('numbered_choices', True)):
                return
            if (state
                    and not state.get('allow_other', True) and index >= len(state['choices'])):
                return
            return native(event)

        return handler

    def _clarify_batch_enter(self, state):
        if (state.get('choices')
                and not state.get('allow_other', True)):
            if state.get('multi_select'):
                state['selected_indices'].discard(len(state['choices']))
            elif state.get('selected', 0) >= len(state['choices']):
                return
        return super()._clarify_batch_enter(state)
