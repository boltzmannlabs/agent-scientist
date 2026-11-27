"""SCI-owned terminal surfaces layered over the native skin loader."""
from typing import Dict
from hermes_cli.skin_engine import get_active_skin
from .skin_defaults import DEFAULT_COLORS

_STYLE_PALETTE = (
    ("prompt", "prompt", DEFAULT_COLORS["prompt"]), ("input_rule", "input_rule", DEFAULT_COLORS["input_rule"]),
    ("title", "banner_title", DEFAULT_COLORS["banner_title"]), ("text", "banner_text", DEFAULT_COLORS["banner_text"]),
    ("dim", "banner_dim", DEFAULT_COLORS["banner_dim"]), ("label", "ui_label", "@title"),
    ("warn", "ui_warn", DEFAULT_COLORS["ui_warn"]),
    ("error", "ui_error", DEFAULT_COLORS["ui_error"]), ("status_bg", "status_bar_bg", DEFAULT_COLORS["status_bar_bg"]),
    ("status_text", "status_bar_text", "@text"), ("status_strong", "status_bar_strong", "@title"),
    ("status_dim", "status_bar_dim", "@dim"), ("ok", "ui_ok", DEFAULT_COLORS["ui_ok"]),
    ("status_good", "status_bar_good", "@ok"), ("status_warn", "status_bar_warn", "@warn"),
    ("accent", "banner_accent", "@warn"), ("status_bad", "status_bar_bad", "@accent"),
    ("status_critical", "status_bar_critical", "@error"), ("voice_bg", "voice_status_bg", "@status_bg"),
    ("menu_bg", "completion_menu_bg", DEFAULT_COLORS["completion_menu_bg"]),
    ("menu_current_bg", "completion_menu_current_bg", DEFAULT_COLORS["completion_menu_current_bg"]),
    ("menu_meta_bg", "completion_menu_meta_bg", "@menu_bg"),
    ("menu_meta_current_bg", "completion_menu_meta_current_bg", "@menu_current_bg"),
    ("hint", "hint_text", "@dim"), ("choice", "choice_text", "@dim"))

_STYLE_TEMPLATES = {
    "input-area": "",  # terminal default fg/bg — `prompt` styles the symbol, NOT typed text
    "placeholder": "{hint} italic", "prompt": "{prompt}", "prompt-working": "{dim} italic",
    "hint": "{hint} italic",
    "status-bar": "bg:{status_bg} {status_text}", "status-bar-strong": "bg:{status_bg} {status_strong} bold",
    "status-bar-session-title": "bg:{badge_bg} {badge_fg} bold",
    "status-bar-dim": "bg:{status_bg} {status_dim}", "status-bar-good": "bg:{status_bg} {status_good} bold",
    "status-bar-warn": "bg:{status_bg} {status_warn} bold", "status-bar-bad": "bg:{status_bg} {status_bad} bold",
    "status-bar-critical": "bg:{status_bg} {status_critical} bold",
    "subagent-dock": "bg:{status_bg} {status_text}",
    "subagent-dock.heading": "bg:{status_bg} {status_strong} bold",
    "subagent-dock.selected": "bg:{menu_current_bg} {text} bold",
    "input-rule": "{input_rule}", "image-badge": "{label} bold",
    "completion-menu": "bg:{menu_bg} {text}", "completion-menu.completion": "bg:{menu_bg} {text}",
    "completion-menu.completion.current": "bg:{menu_current_bg} {title}",
    "completion-menu.meta.completion": "bg:{menu_meta_bg} {dim}",
    "completion-menu.meta.completion.current": "bg:{menu_meta_current_bg} {label}",
    "clarify-border": "{input_rule}", "clarify-title": "{title} bold", "clarify-question": "{text} bold",
    "clarify-choice": "{choice}", "clarify-selected": "{title} bold", "clarify-active-other": "{title} italic",
    "clarify-countdown": "{input_rule}",
    "clarify-hint": "{hint} italic",
    "sudo-prompt": "{error} bold", "sudo-border": "{input_rule}", "sudo-title": "{error} bold",
    "sudo-text": "{text}",
    "secret-prompt": "{title} bold", "secret-border": "{input_rule}",
    "secret-title": "{title} bold", "secret-text": "{text}",
    "secret-input": "bg:{menu_bg} {text}",
    "secret-link": "{label} underline", "secret-label": "{label} bold",
    "approval-border": "{input_rule}", "approval-title": "{warn} bold", "approval-desc": "{text} bold",
    "approval-cmd": "{dim} italic", "approval-choice": "{choice}", "approval-selected": "{title} bold",
    "voice-status": "bg:{voice_bg} {label}", "voice-status-recording": "bg:{voice_bg} {error} bold"}

def get_prompt_toolkit_style_overrides() -> Dict[str, str]:
    """Return prompt_toolkit style overrides derived from the active skin."""
    try:
        skin = get_active_skin()
    except Exception:
        return {}
    # Only the prompt symbol uses `prompt`; typed text inherits the terminal foreground.
    # Every read goes through skin.get_color (cli.py wraps it for light-mode remapping).
    palette: Dict[str, str] = {}
    for name, key, fallback in _STYLE_PALETTE:
        palette[name] = skin.get_color(key, palette[fallback[1:]] if fallback.startswith("@") else fallback)
    # Native CLI surfaces are dark-only; shared light palette data is for GUI clients.
    paired = skin.dark_colors
    badge_colors = {**skin.colors, **paired}
    palette["badge_bg"] = badge_colors.get(
        "status_bar_strong", badge_colors.get("banner_title", DEFAULT_COLORS["banner_title"]))
    palette["badge_fg"] = badge_colors.get("status_bar_bg", DEFAULT_COLORS["status_bar_bg"])
    styles = {cls: tpl.format(**palette) for cls, tpl in _STYLE_TEMPLATES.items()}
    surface = skin.get_color("terminal_elevated")
    if surface:
        styles["input-area"] = f"bg:{surface} {palette['text']}"
        styles["prompt"] = f"bg:{surface} {skin.get_color('ui_accent')} bold"
        styles["status-bar-session-title"] = f"bg:{palette['status_bg']} {palette['status_dim']}"
        panel_surface = skin.get_color("panel_bg", surface)
        for name in styles:
            if name != "secret-input" and name.startswith(("clarify-", "approval-", "sudo-", "secret-")):
                styles[name] = f"bg:{panel_surface} {styles[name]}"
        for name in ("clarify-selected", "approval-selected"):
            styles[name] = f"bg:{palette['menu_current_bg']} {palette['title']} bold"
    return styles


def activate_product_default():
    """Legacy default means SCI's palette; an authored default skin remains private."""
    from plugins.boltzmann.host import get_home
    from hermes_cli.skin_engine import set_active_skin
    skin=get_active_skin()
    if skin.name=='default' and not (get_home()/'skins/default.yaml').exists():
        skin=set_active_skin('neon-theme')
    return skin
