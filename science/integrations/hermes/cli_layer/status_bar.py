"""Original SCI status layout, adaptive context meter and profile/side indicators."""
from __future__ import annotations
import shutil
from typing import Optional
from agent.i18n import t
from hermes_cli.banner import _format_context_length
_SB="class:status-bar"
_DIM="class:status-bar-dim"
_STRONG="class:status-bar-strong"


def side_label(cli):
    controller=getattr(cli,'_parent_side_controller',None) or getattr(cli,'_side_controller',None)
    if controller is None:return ''
    if not controller.active:return f'Ctrl+/ side · {len(cli._side_deck.sides)} open'
    ui=controller.ui
    waiting=ui is not None and any(getattr(ui,key,None) for key in (
        '_approval_state','_clarify_state','_secret_state','_sudo_state','_connection_state'))
    status='waiting for input' if waiting else controller.outcome
    return f'Side {controller.number} · {status} · Ctrl+/ switch · Ctrl+C copy/close'


class StatusBarPresentationMixin:
    def _status_bar_model_name(self):
        # Usage frames can still describe the last turn when the selected route has changed.
        if current := getattr(self, '_sci_model_switch_from', None):
            return current
        if not getattr(self, '_agent_running', False) and self.model:
            return self.model
        return super()._status_bar_model_name()

    def _get_status_bar_session_title(self):
        side = getattr(self, '_parent_side_controller', None)
        return side.title if side is not None else super()._get_status_bar_session_title()

    def _status_bar_segments(
        self, snapshot, width: int, field_set, yolo_active: bool, *, styled: bool,
        hidden_fields=()) -> list:
        """Ordered status-bar segments for one width tier (<52 / <76 / wide), each a list of
        ``(style, text)`` fragments. Shared by the plain-text and prompt_toolkit renderers so
        the two can never drift; ``styled`` selects the graphical context bar."""
        from cli import format_token_count_compact
        setup = self._sci_model_setup()
        model_short = setup[0] if setup else snapshot["model_short"]
        duration_label = snapshot["duration"]
        goal_segment = self._status_bar_goal_segment(snapshot)
        focus_label = snapshot.get("focus_label") or ""

        def _ok(name: str) -> bool:
            return name not in hidden_fields and (field_set is None or name in field_set)

        segs: list = []
        from science_layer.profile_label import profile_label
        label = self._trim_status_bar_text(profile_label(), max(4, min(20, width // 5)))
        segs.append([(_STRONG if styled else "", f"[{label}]")])
        from science_layer.status_bar import side_label
        if side_status := side_label(self):
            segs.append([(_STRONG if styled else "", side_status)])

        def add(name, style, text):
            if _ok(name):
                segs.append([(style, text)])

        def add_count(name, key, glyph, style=_STRONG):
            count = snapshot.get(key, 0)
            if count:
                add(name, style(count) if callable(style) else style, f"{glyph} {count}")

        if _ok("model"):
            if styled:
                segs.append([(_SB, " ☤ "), (_STRONG, model_short)])
            else:
                segs.append([("", f"☤ {model_short}")])
        narrow, wide = width < 52, width >= 76
        if narrow:
            # Narrow bars put duration ahead of the goal segment; the other tiers reverse it.
            add("duration", _DIM, duration_label)
        else:
            percent = snapshot["context_percent"]
            mark = "~" if snapshot.get("context_estimated") else ""
            percent_label = f"{mark}{percent}%" if percent is not None else "--"
            if not setup and wide and _ok("context_detail"):
                if snapshot["context_length"]:
                    ctx_total = _format_context_length(snapshot["context_length"])
                    ctx_used = format_token_count_compact(snapshot["context_tokens"])
                    pin = t("cli.status_bar.ctx_pinned") if snapshot.get("context_pinned") else ""
                    context_label = f"{mark}{ctx_used}/{ctx_total}{pin}"
                else:
                    context_label = t("cli.status_bar.ctx_unknown")
                segs.append([(_DIM, context_label)])
            if not setup and _ok("context_pct"):
                bar_style = "class:status-bar-strong" if styled else ""
                if wide and styled:
                    from science_layer.cli_context_meter import context_meter
                    total = snapshot.get("context_length")
                    fill_percent = snapshot["context_tokens"] / total * 100 if total else percent
                    prefix_width = sum(self._status_bar_display_width(v) for seg in segs for _, v in seg)
                    prefix_width += 3 * len(segs)
                    battery = snapshot.get("battery_label") if _ok("battery") else ""
                    if battery:
                        prefix_width += self._status_bar_display_width(battery) + 3
                    available = width - prefix_width - self._status_bar_display_width(percent_label) - 4
                    meter_width = max(4, min(14, width - 60, available))
                    segs.append([
                        *context_meter(fill_percent, width=meter_width + 2),
                        (_DIM, " "), (bar_style, percent_label),
                    ])
                else:
                    segs.append([(bar_style, percent_label)])
            cache = self._cache_hit_rate(snapshot, precision=1 if wide else 0)
            if cache:
                add("cache_hit", self._cache_hit_rate_style(cache[0]), cache[1])
            if wide:
                for name, key, glyph in (
                    ("latency", "avg_latency_label", "◷"), ("tps", "avg_velocity_label", "↑")):
                    label = snapshot.get(key) or ""
                    if label:
                        add(name, _DIM, f"{glyph} {label}")
            add_count("compressions", "compressions", "🗜️", self._compression_count_style)
            add_count("bg_tasks", "active_background_tasks", "▶")
            add_count("bg_processes", "active_background_processes", "⚙")
            add_count("bg_subagents", "active_background_subagents", "⛓")
        if goal_segment:
            add("goal", _STRONG, goal_segment)
        git_branch = snapshot.get("git_branch") or ""
        if git_branch:
            add("git_branch", _DIM, f"⎇ {git_branch}")
        if not narrow:
            add("duration", _DIM, duration_label)
        if wide:
            for name in ("prompt_elapsed", "idle_since"):
                label = snapshot.get(name)
                if label:
                    add(name, _DIM, label)
        if focus_label:
            add("focus", _STRONG, focus_label)
        if yolo_active:
            add("yolo", "class:status-bar-yolo", t("cli.status_bar.yolo_badge"))
        if wide:
            # Session token total (Σ) — opt-in only via an explicit fields list.
            total_tokens = snapshot.get("session_total_tokens", 0)
            if total_tokens and field_set is not None and "total_tokens" in field_set:
                segs.append([(_DIM, f"Σ{format_token_count_compact(total_tokens)}")])
        if len(segs) == 1:
            segs.append([(_STRONG if styled else "", f"☤ {model_short}")])
        return segs

    def _build_status_bar_text(self, width: Optional[int] = None) -> str:
        """Compact one-line session status string for the TUI footer."""
        try:
            snapshot = self._get_status_bar_snapshot()
            if width is None:
                width = self._get_tui_terminal_width()
            model_short = snapshot["model_short"]
            battery_label = snapshot.get("battery_label") or ""
            field_set = self._get_status_bar_field_set()
            show_title = field_set is None or "title" in field_set
            session_title = (snapshot.get("session_title") or "") if show_title else ""
            segs = self._status_bar_segments(
                snapshot, width, field_set, self._is_session_yolo_active(), styled=False)
            parts = ["".join(t for _, t in seg) for seg in segs] or [f"☤ {model_short}"]
            # Narrow bars always join the battery with │; wider tiers use the tier separator.
            if battery_label:
                parts.insert(0, battery_label)
            if width < 52:
                text = f"{parts[0]} │ " + " · ".join(parts[1:]) if battery_label else " · ".join(parts)
            else:
                text = (" · " if width < 76 else " │ ").join(parts)
            return self._right_align_status_title(text, session_title, width)
        except Exception:
            return f"☤ {self.model if getattr(self, 'model', None) else 'Sci'}"

    def _get_status_bar_fragments(self):
        if (
            not self._status_bar_visible
            or getattr(self, "_model_picker_state", None)
            or getattr(self, "_command_palette_state", None)):
            return []
        try:
            snapshot = self._get_status_bar_snapshot()
            # prompt_toolkit's own width: shutil's can be stale (esp. over SSH) and an overflow
            # produces duplicated status-bar rows over long sessions.
            width = self._get_tui_terminal_width()
            field_set = self._get_status_bar_field_set()

            def _ok(name: str) -> bool:
                return field_set is None or name in field_set

            session_title = (snapshot.get("session_title") or "") if _ok("title") else ""
            segs = self._status_bar_segments(
                snapshot, width, field_set, self._is_session_yolo_active(), styled=True)
            sep = " · " if width < 76 else " │ "
            framed = self._sci_model_setup() is None and width >= 76 and _ok("context_pct")
            if framed:
                # Free the user-selected low-priority fields before clipping any content.
                hidden = set()
                title = self._status_title_badge(session_title, width)
                budget = title[1] if title else width
                for field in ("tps", "duration", "prompt_elapsed", "idle_since"):
                    used = sum(self._status_bar_display_width(v) for seg in segs for _, v in seg)
                    used += len(sep) * max(0, len(segs) - 1) + 1
                    if used <= budget:
                        break
                    hidden.add(field)
                    segs = self._status_bar_segments(
                        snapshot, width, field_set, self._is_session_yolo_active(),
                        styled=True, hidden_fields=hidden)
            frags: list = []
            for seg in segs or [[(_SB, " ☤ "), (_STRONG, snapshot["model_short"])]]:
                if frags:
                    frags.append((_DIM, sep))
                frags.extend(seg)
            # Stash indicator (📌 N) after every width tier so a parked draft is never
            # invisible; before the battery prepend, and the first thing the trim drops.
            try:
                stash_indicator = self._prompt_stash.indicator()
            except Exception:
                stash_indicator = ""
            if stash_indicator and _ok("stash"):
                frags.extend([(_DIM, " · "), (_STRONG, stash_indicator)])
            frags.append((_SB, " "))  # one-cell right margin
            # Battery is the first element when enabled: prepend ahead of the ☤ marker.
            battery_label = snapshot.get("battery_label") or ""
            if battery_label and _ok("battery"):
                battery_style = self._battery_status_style(snapshot.get("battery_category", "dim"))
                frags[0:0] = [(_SB, " "), (battery_style, battery_label), (_DIM, " │")]

            vim_label = self._vim_mode_label()
            if framed:
                from science_layer.cli_context_meter import frame_status
                if vim_label:
                    frags.extend([(_DIM, " │ "), (_STRONG, vim_label), (_SB, " ")])
                used = sum(self._status_bar_display_width(value) for _, value in frags)
                title = self._status_title_badge(session_title, width)
                # A title badge must never truncate the meter or its numeric percentage.
                if title and used <= title[1]:
                    frags = self._right_align_status_title_fragments(frags, session_title, width)
                return frame_status(frags, width)
            frags = self._right_align_status_title_fragments(frags, session_title, width)
            if vim_label:
                frags.extend([(_DIM, " │ "), (_STRONG, vim_label), (_SB, " ")])
            total_width = sum(self._status_bar_display_width(text) for _, text in frags)
            if total_width > width:
                plain_text = "".join(text for _, text in frags)
                return [(_SB, self._trim_status_bar_text(plain_text, width))]
            return frags
        except Exception:
            return [(_SB, f" {self._build_status_bar_text()} ")]
