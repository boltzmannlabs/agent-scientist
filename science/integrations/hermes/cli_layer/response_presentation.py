"""SCI response framing and the gateway-reported usage footer."""
from rich import box
from rich.panel import Panel
from rich.text import Text

from plugins.boltzmann.model_response import split_usage_suffix


def split_gateway_footer(response, result):
    """Separate the existing plugin's display suffix, never parse model prose as billing.

    Native transform metadata and the Boltzmann provider identify the decorated
    reply. No token arithmetic, balance lookup or billing request occurs here.
    The persisted response and pre-transform text are left untouched.
    """
    if not isinstance(response, str) or not isinstance(result, dict):
        return response, ()
    if (result.get('provider') != 'boltzmann_models' or not result.get('response_transformed')
            or result.get('failed') or result.get('partial')):
        return response, ()
    body, footer = split_usage_suffix(response)
    original = result.get('pre_transform_response')
    if original is not None and body != original:
        return response, ()
    return body, footer


def assistant_message_panel(text, *, mode='render', width=None):
    """SCI's response panel, shared for ordinary and gateway-backed answers."""
    from cli import _maybe_remap_for_light_mode, _render_final_assistant_content
    from hermes_cli.skin_engine import get_active_skin
    skin = get_active_skin()
    label = skin.get_branding('response_label', '☤ Sci')
    color = _maybe_remap_for_light_mode(skin.get_color('response_border', '#B93586'))
    text_color = _maybe_remap_for_light_mode(skin.get_color('banner_text', '#FFE3ED'))
    if surface := skin.get_color('terminal_bg', ''):
        text_color += f' on {surface}'
    return Panel(_render_final_assistant_content(text, mode=mode),
        title=Text(label, style=color + ' bold'), title_align='left',
        border_style=color, style=text_color, box=box.HORIZONTALS,
        padding=(1, 1), width=width)


class ResponsePresentationMixin:
    def _build_response_panel(self, response, *, mode, **styles):
        return assistant_message_panel(response, mode=mode, width=self._scrollback_box_width())

    def _stream_response_header(self, label, *, width=None):
        from cli import _ACCENT, _RST
        fill = (width if width is not None else self._scrollback_box_width())
        fill -= 3 + self._status_bar_display_width(label)
        return f"\n{_ACCENT}─ {label} {'─' * max(fill, 0)}{_RST}\n"

    def _stream_response_footer(self):
        from cli import _ACCENT, _RST
        return f"{_ACCENT}{'─' * self._scrollback_box_width()}{_RST}"

    def _chat_print_response_panel(self, turn, response):
        body, footer = split_gateway_footer(response, turn.result)
        super()._chat_print_response_panel(turn, body)
        if footer:
            from cli import _DIM, _RST, _cprint
            for line in footer:
                _cprint(f'  {_DIM}{line}{_RST}')
