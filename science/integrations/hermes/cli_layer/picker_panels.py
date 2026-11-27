"""SCI overlay presentation shared by every native CLI picker and secure prompt.

Selection, approval and authentication remain owned by the native modal controllers.
"""
from agent.i18n import t
from hermes_cli.cli_tui_mixin import (
    _PANEL_RESERVED_BELOW, _approval_choice_label, _prefix_wrapped_rows, _term_rows, _tn, _wrap_rows,
)
from .picker_panel import _Panel


class PickerPanelsMixin:
    def _get_slash_confirm_display_fragments(self):
        """Render the /new-/clear-style confirmation panel."""
        from cli import _panel_box_width, _wrap_panel_text_keep_ws
        state = self._slash_confirm_state
        if not state:
            return []
        wrap = _wrap_panel_text_keep_ws
        title = state.get("title") or t("cli.tui.confirm_title")
        detail = state.get("detail") or ""
        choices = state.get("choices") or []
        selected = state.get("selected", 0)
        footer = t("cli.tui.confirm_footer")
        choice_labels = [
            f"{'❯' if idx == selected else ' '} {label} — {desc}"
            for idx, (_value, label, desc) in enumerate(choices)]

        preview_lines = [w for line in detail.splitlines() for w in wrap(line, 72)]
        preview_lines.extend(w for _i, w in _wrap_rows(wrap, choice_labels, 72, "    "))
        preview_lines.append(footer)
        box_width = _panel_box_width(title, preview_lines, min_width=56, max_width=86)
        inner_text_width = max(8, box_width - 2)
        detail_wrapped = [w for line in detail.splitlines() for w in wrap(line, inner_text_width)]
        choice_wrapped = _wrap_rows(wrap, choice_labels, inner_text_width, "    ")

        chrome_full = 6
        available = max(0, _term_rows() - _PANEL_RESERVED_BELOW)
        max_detail_rows = min(8, max(1, available - chrome_full - len(choice_wrapped)))
        if len(detail_wrapped) > max_detail_rows:
            detail_wrapped = detail_wrapped[:max(1, max_detail_rows - 1)] + [t("cli.tui.detail_truncated")]

        panel = _Panel('class:approval-border', box_width)
        panel.row('class:approval-title', title)
        panel.blank()
        for wrapped in detail_wrapped:
            panel.row('class:approval-desc', wrapped)
        panel.blank()
        for idx, wrapped in choice_wrapped:
            style = 'class:approval-selected' if idx == selected else 'class:approval-choice'
            panel.row(style, wrapped)
        panel.blank()
        panel.row('class:approval-cmd', footer)
        return panel.close()

    def _get_approval_display_fragments(self):
        """Render the dangerous-command approval panel.

        Layout priority: title + command + choices must always render, even in a short terminal
        or with a long multi-paragraph description. The description sits at the bottom
        and is truncated to the remaining row budget, so HSplit never clips approve/deny off-screen.
        """
        from cli import _panel_box_width, _wrap_panel_text_keep_ws
        state = self._approval_state
        if not state:
            return []
        wrap = _wrap_panel_text_keep_ws
        command = state["command"]
        description = state["description"]
        choices = state["choices"]
        selected = state.get("selected", 0)
        show_full = state.get("show_full", False)
        title = t("cli.tui.approval_title")

        preview_lines = wrap(description, 60)
        preview_lines.extend(wrap(command, 60))
        for i, choice in enumerate(choices):
            prefix = '❯ ' if i == selected else '  '
            label = _approval_choice_label(choice)
            preview_lines.extend(wrap(f"{prefix}{label}", 60, subsequent_indent="  "))
        box_width = _panel_box_width(title, preview_lines)
        inner_text_width = max(8, box_width - 2)

        # Pre-wrap the mandatory content — command + choices must always render.
        cmd_wrapped = wrap(command, inner_text_width)
        if not show_full and "view" in choices and len(cmd_wrapped) > 4:
            cmd_wrapped = cmd_wrapped[:3] + wrap(
                t("cli.tui.approval_choose_full", label=t("cli.tui.approval_view")), inner_text_width)
        choice_labels = [
            f"{'◉' if i == selected else '○'} {_approval_choice_label(choice)}"
            for i, choice in enumerate(choices)]
        choice_wrapped = _wrap_rows(wrap, choice_labels, inner_text_width, "    ")

        # Row budget so HSplit never clips the command or choices. Full chrome = top border +
        # title + blank + blank-between-cmd/choices + bottom border (5); when that doesn't fit,
        # drop the separator blanks (3) so every choice stays on-screen in compact terminals.
        available = max(0, _term_rows() - _PANEL_RESERVED_BELOW)
        use_compact_chrome = 5 + len(cmd_wrapped) + len(choice_wrapped) > available
        chrome_rows = 3 if use_compact_chrome else 5

        # A command too long to leave room for the choices (e.g. "view" on a multi-hundred-char
        # command) is truncated so approve/deny still render; keep at least 1 command row.
        max_cmd_rows = max(1, available - chrome_rows - len(choice_wrapped))
        if len(cmd_wrapped) > max_cmd_rows:
            keep = max(1, max_cmd_rows - 1) if max_cmd_rows > 1 else 1
            cmd_wrapped = cmd_wrapped[:keep] + wrap(
                t("cli.tui.approval_command_truncated"), inner_text_width)

        # Remaining rows go to the description (minus the blank separator in full mode), capped
        # at 10 so the panel stays compact even on huge terminals.
        mandatory_no_desc = chrome_rows + len(cmd_wrapped) + len(choice_wrapped)
        available_for_desc = available - mandatory_no_desc - (0 if use_compact_chrome else 1)
        available_for_desc = max(0, min(available_for_desc, 10))
        desc_wrapped = wrap(description, inner_text_width) if description else []
        if available_for_desc < 1 or not desc_wrapped:
            desc_wrapped = []
        elif len(desc_wrapped) > available_for_desc:
            desc_wrapped = desc_wrapped[:max(1, available_for_desc - 1)] + [t("cli.tui.approval_description_truncated")]

        # Render title → command → choices → description; description last so any overflow
        # clips the least-critical content, never the command or choices.
        panel = _Panel('class:approval-border', box_width)
        panel.row('class:approval-title', title)
        if not use_compact_chrome:
            panel.blank()
        for wrapped in cmd_wrapped:
            panel.row('class:approval-cmd', wrapped)
        if not use_compact_chrome:
            panel.blank()
        for i, wrapped in choice_wrapped:
            style = 'class:approval-selected' if i == selected else 'class:approval-choice'
            panel.row(style, wrapped)
        if desc_wrapped:
            if not use_compact_chrome:
                panel.blank()
            for wrapped in desc_wrapped:
                panel.row('class:approval-desc', wrapped)
        return panel.close()

    def _render_scroll_list_panel(self, state, title, hint, labels, *, min_width, max_width, indent, heading=""):
        """Titled panel with a hint row and a scrolling selectable list (model picker, palette).

        The panel renders into a Window with no max height, so the visible slice is limited to
        the terminal rows or the bottom border and trailing items get clipped on long lists
        (e.g. Ollama Cloud's 36+ models). ``state["_row_scroll_offset"]`` tracks rendered rows, including wrapped labels.
        """
        from cli import _panel_box_width, _wrap_panel_text
        from .picker_viewport import visible_panel_rows
        hints = list(hint) if isinstance(hint, (list, tuple)) else [hint]
        box_width = _panel_box_width(title, [heading, *hints] + labels, min_width=min_width, max_width=max_width)
        # ``_Panel.row`` pads every row to ``box_width - 2``, so that is the real
        # body width. Keep the wrap budget in sync with it and reserve the
        # leading cell for the cursor/indent applied below, rather than the old
        # blanket ``- 6`` which wrapped long labels two columns early.
        inner_text_width = max(8, box_width - 2)
        label_width = max(8, inner_text_width - max(2, len(indent)))
        selected = state.get("selected", 0)
        panel = _Panel('class:clarify-border', box_width, title, 'class:clarify-title')
        panel.blank()
        header = heading or hints[0]
        header_style = 'class:clarify-question' if heading else 'class:clarify-hint'
        for line in _wrap_panel_text(header, inner_text_width):
            panel.row(header_style, line)
        panel.blank()
        rows, selected_row = [], 0
        for idx in range(len(labels)):
            style = 'class:clarify-selected' if idx == selected else 'class:clarify-choice'
            if idx == selected:
                selected_row = len(rows)
            # Both radio markers occupy the same cells; wrapped labels stay aligned.
            lead = '◉ ' if idx == selected else '○ '
            for wrapped in _prefix_wrapped_rows(
                _wrap_panel_text, labels[idx], label_width, lead, indent
            ):
                rows.append((style, wrapped))
        footer = [line for text in (hints if heading else hints[1:])
                  for line in _wrap_panel_text(text, inner_text_width)]
        chrome = 5 + len(_wrap_panel_text(header, inner_text_width)) + len(footer)
        for style, wrapped in visible_panel_rows(state, rows, selected_row, panel_chrome=chrome):
            panel.row(style, wrapped)
        panel.blank()
        for line in footer:
            panel.row('class:clarify-hint', line)
        return panel.close()

    def _get_model_picker_display_fragments(self):
        state = self._model_picker_state
        if not state:
            return []
        heading = ""
        if state.get("stage", "provider") == "provider":
            title = t("cli.tui.picker_title_provider")
            from plugins.boltzmann.authentication import PLATFORM_URL
            choices = []
            providers = state.get("providers") or []
            for p in providers:
                if p.get("sci_boltzmann_login"):
                    choices.append(f"Boltzmann models · Sign-in required · {PLATFORM_URL}")
                    continue
                count = p.get("total_models", len(p.get("models", [])))
                label = _tn("cli.tui.picker_provider_row", count, name=p['name'])
                if p.get("is_current"):
                    label += t("cli.tui.picker_current_marker")
                choices.append(label)
            choices.append(t("cli.shared.cancel"))
            _unknown = t("cli.shared.unknown")
            selected = state.get("selected", 0)
            if 0 <= selected < len(providers) and providers[selected].get("sci_boltzmann_login"):
                hint = "Press Enter to sign in to Boltzmann in this profile."
            else:
                hint = t("cli.tui.picker_current_hint",
                         model=state.get('current_model', _unknown),
                         provider=state.get('current_provider', _unknown))
        elif state.get("stage") == "reasoning":
            from hermes_cli.cli_model_switch_mixin import _picker_reasoning_rows
            result = state.get("switch_result")
            picked = getattr(result, "new_model", "") or t("cli.shared.noun_model")
            title = t("cli.tui.picker_title_effort", model=picked)
            rc = self.reasoning_config
            current = ("none" if isinstance(rc, dict) and rc.get("enabled") is False
                       else (rc or {}).get("effort", "medium") if isinstance(rc, dict) else "medium")
            choices = [t("cli.tui.picker_current_labeled", label=label) if value == current else label
                       for value, label in _picker_reasoning_rows()]
            choices += [t("cli.shared.back"), t("cli.shared.cancel")]
            hint = t("cli.tui.picker_effort_hint")
        else:
            provider_data = state.get("provider_data") or {}
            model_list = state.get("model_list") or []
            title = provider_data.get('name', provider_data.get('slug', t("cli.tui.picker_provider_fallback")))
            heading = t("cli.tui.picker_select_hint", count=len(model_list))
            # Fuzzy filter narrows the concrete list; selection still resolves to a real entry via
            # the filtered_pairs index mapping, so this never makes model resolution ambiguous.
            _query = state.get("filter", "") or ""
            filtered_pairs = self._filter_model_picker_entries(model_list, _query)
            state["_filtered_pairs"] = filtered_pairs
            model_labels = [e for (_i, e) in filtered_pairs]
            from hermes_cli.model_picker_usage import annotate_window_plan_rows
            row_labels, limit_line = annotate_window_plan_rows(provider_data, model_labels)
            choices = row_labels + [t("cli.shared.back"), t("cli.shared.cancel")]
            if _query:
                hint = t("cli.tui.picker_filter_hint", query=_query, shown=len(model_labels), total=len(model_list))
            elif model_list:
                hint = t("cli.tui.hint_approval") + " · Esc " + t("cli.shared.cancel")
            else:
                hint = t("cli.tui.picker_empty")
            # Window plan past an allowance: say once what happens next (pay as you go or wait), above the hint.
            if limit_line:
                hint = [limit_line, hint]
        return self._render_scroll_list_panel(
            state, title, hint, choices, min_width=46, max_width=84, indent='  ', heading=heading)

    def _render_sudo_style_panel(
        self, title: str, body_lines: list[str], row_styles: list[str] | None = None,
        *, tone: str = "sudo",
    ):
        """Shared secure-input framing, with distinct credential and sudo tones."""
        from cli import _panel_box_width
        from rich.console import Console
        from rich.text import Text
        box_width = _panel_box_width(title, body_lines)
        panel = _Panel(f'class:{tone}-border', box_width, title, f'class:{tone}-title')
        console = Console(width=max(1, box_width - 2))
        panel.blank()
        for i, text in enumerate(body_lines):
            if i == len(body_lines) - 1 and i > 0:
                panel.blank()
            style = row_styles[i] if row_styles and i < len(row_styles) else f'class:{tone}-text'
            for wrapped in Text(text).wrap(console, max(1, box_width - 2), overflow="fold"):
                panel.row(style, wrapped.plain)
        panel.blank()
        return panel.close()

    def _get_secret_display_fragments(self):
        state = self._secret_state
        if not state:
            return []
        prompt = state.get("prompt") or t(
            "cli.tui.secret_prompt", var_name=state.get('var_name', t("cli.tui.secret_fallback_name")))
        help_text = (state.get("metadata") or {}).get("help")
        content_lines = [prompt, t("cli.tui.secret_body")]
        if help_text:
            content_lines.insert(1, str(help_text))
        title = t("cli.tui.secret_title")
        styles = None
        if state.get("var_name") == "BOLTZMANN_API_KEY":
            title = "Boltzmann login"
            content_lines[:0] = ["Get your API key by logging in at:", "https://app.boltzmann.co/home", ""]
            styles = ['class:secret-text', 'class:secret-link', 'class:secret-text', 'class:secret-label']
        return self._render_sudo_style_panel(title, content_lines, styles, tone="secret")
