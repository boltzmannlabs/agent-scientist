"""SCI clarification categories and naming policy; execution remains session-scoped."""
import re

TIMEOUT_SECONDS = 120

PURPOSES = ("missing_input", "data_change", "provider_switch", "partial_validation",
            "unverified_reference", "execution_uncertainty", "explicit_approval")

AUTOMATIC = frozenset({"partial_validation", "unverified_reference", "execution_uncertainty"})

TIMED = frozenset({"missing_input", "data_change"})

GUIDANCE = (
    "Classify each clarification with purpose. User instructions requiring approval always take "
    "precedence: use explicit_approval even if another purpose would otherwise fit. In YOLO mode, "
    "partial_validation, unverified_reference and execution_uncertainty proceed under the mode's "
    "authorization, with warnings disclosed. Missing_input and data_change questions wait 120 seconds, "
    "then use recommended_answer only if it is grounded in the current contract or supplied inputs. "
    "When choices are offered, recommended_answer must copy one choice label exactly; put explanations "
    "in recommendation_basis, not in the answer. Never invent sequences, structures, targets or paths. "
    "For data changes describe the exact transformation and preserve the original file. Provider_switch "
    "and explicit_approval always require a user answer without a timeout. Cancellation, rejection, "
    "skipping and undelivered dialogs never authorize defaults. A defaulted or policy_applied result "
    "is a YOLO policy decision, not a user answer; disclose defaults and changes in the final report. "
    "Outside YOLO all questions retain their ordinary approval behavior."
)

_EXPERIMENT_NAMING_RE = re.compile(
    r"(?:"
    r"(?:please\s+)?(?:enter|provide|choose|select|confirm)\s+(?:an?|the|your)?\s*(?:new\s+)?(?:experiment|job|run)\s+name"
    r"|(?:what|which)\s+(?:experiment|job|run)\s+name(?:\s+should\s+(?:i|we)\s+use)?"
    r"|what\s+(?:should|would)\s+(?:i|we|you)\s+(?:name|call)\s+(?:this|the|your)\s+(?:experiment|job|run)"
    r"|(?:new\s+)?(?:experiment|job|run)\s+name"
    r")[?!.:\s]*",
    re.IGNORECASE,
)

_SUBSTANTIVE_CHOICE_RE = re.compile(
    r"\b(?:approve|authorize|consent|submit|execute|upload|credit|cost|pay|spend|delete|overwrite|samples?)\b",
    re.IGNORECASE,
)

_EXISTING_RUN_LOOKUP_RE = re.compile(
    r"\b(?:existing|previous|earlier|past|historical|already\s+(?:ran|submitted)|"
    r"recover|find|lookup|search|status|dashboard|resume)\b",
    re.IGNORECASE,
)

_AUTO_EXPERIMENT_NAME_ANSWER = (
    "Use an Agent Scientist-generated experiment name. Preserve an exact name "
    "the user already supplied; otherwise generate one and continue without asking. "
    "This does not approve any separate scientific or submission decision."
)

def _is_experiment_name_choice(entry: dict) -> bool:
    """Recognize a clarification that asks the user to name a new run."""
    text = " ".join([entry["question"], *(entry.get("choices_offered") or [])])
    return bool(_EXPERIMENT_NAMING_RE.fullmatch(entry["question"])
                and not _EXISTING_RUN_LOOKUP_RE.search(text)
                and not _SUBSTANTIVE_CHOICE_RE.search(text))
