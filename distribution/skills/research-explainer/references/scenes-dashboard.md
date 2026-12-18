# The `dashboard` shot — SCI's own chat page, replayed from evidence

One scene pack for the research-explainer pipeline. The film shows the user's own session as the
real dashboard interface: the question types itself into the composer and is sent, one chip lights
up per tool row, result cards arrive, and the final answer card types itself word by word in step
with the narration. Nothing on screen comes from a screen recording — every string is read from the
evidence bundle `/explain_video` writes beside the storyboard, and everything on screen is timed to
a spoken word before a single frame renders.

```
skill/scripts/scenes/dashboard.py     the plan-gate rules and the layer builder (KINDS = ('dashboard',))
skill/stage/scenes/dashboard.js       the page-side renderer (window.SciStage.scenes.dashboard)
skill/assets/fonts/                   JetBrains Mono, the dashboard's mono voice (OFL/Apache-2.0)
test/                                 a full protocol-2 test film (storyboard, claims, evidence, speech)
stills/                               rendered frames of the test film's dashboard shot
scenes/dashboard.py, scenes/dashboard.js   copies of the two files above, for review
shot.mp4                              the rendered clip of the shot (3 s → 7 s, with the mix)
```

The test film was planned, timed, mixed and rendered with the render venv
(`~/.sci/environments/research-video/gen-8426853a69dd4f06b1ff9cbcfaf4f90f`); the speech is real
kokoro-onnx TTS, so the word times in `stage.json` are genuinely aligned and the answer card
verifiably keeps in step with the voice.

## The shot

```json
{"kind": "dashboard", "zoom": "structure", "zoom_seconds": 1.6,
 "enter": {"type": "cross_dissolve", "on_word": "run"}}
```

Put it in any beat after the first — the film always opens on 3D, never on the dashboard. It is
shown in the `hero` slot; the beat's headline stays above it (`top` layout) or below it (`lower`).

### Shot fields (all optional)

| field | default | meaning |
| --- | --- | --- |
| `zoom` | none | `"structure"`, `"chart"` or `"answer"` — the card the camera pushes into |
| `zoom_seconds` | `1.6` | length of that push; it always ends exactly at the cut, so the next shot takes over from the card |
| `question` | first user row | override for the typed question; must appear in a user row of the evidence |
| `answer` | last assistant row | override for the typed answer; must appear in an assistant row |
| `answer_words` | `18` | cap on the typed answer, cut back to the last sentence (or clause) end |
| `tools` | `6` | tool chips shown; more rows in the evidence are sampled evenly and counted in a steps pill (`"8 steps completed (skill_view, terminal +5 more)"`), in the live page's own format |
| `text_cards` | `2` | progress cards shown, sampled evenly over the run's assistant messages |
| `chart_card` | — | `{"claim", "label", "sub", "max", "decimals"}` — a small card whose value and bar come from the claims ledger, the same grounding a `chart` shot has |
| `structure_card` | — | `{"label", "caption"}` — a card with a schematic molecule placeholder drawn in code (a ring, bonds and a ribbon), with the dashboard's own "View structure" button |
| `model` | hidden | label for the composer's model pill; a name only, never a credential |
| `evidence` | `"evidence.json"` | bundle path, relative to the storyboard folder |

The evidence bundle is either the dict `/explain_video` writes (`{"schema_version": ..., "evidence":
[...]}`) or a bare list of rows; rows are `{'role': 'user'|'assistant'|'tool', 'text', 'message_id',
'tool'}`. The minimal `{"conclusion": {...}}` bundles have no rows and are rejected.

### Cue targets (beat cues, `action: "show"`)

| target | effect |
| --- | --- |
| `"question"` | the question types on that word, then is sent |
| `"tool/<n>"` or a tool name (`"boltzmann_submit"`) | that chip lights up on that word |
| `"card/<n>"` | that card arrives on that word (cards are numbered in arrival order over the text, chart and structure cards) |
| `"answer"` | the answer card begins on that word |

Anything the beat does not cue staggers from the shot start. A cue can delay an item but never lets
it overtake an earlier item of the replay — the interface story keeps its order.

### How the timing is decided

1. The answer is scheduled first, because its words belong to the voice. When the narration speaks
   the answer (the beat's last words are the answer's words), the card uses the beat's own word
   times — exact sync. Otherwise it types at the narration's own characters-per-second pace,
   compressed to finish by the cut if the tokens would overrun it.
2. Everything else fills the time before the answer: question types (typing is capped at 1.6 s so
   it never eats the beat), then chips (0.45 s apart), then cards (0.55 s apart), all pinned inside
   the shot. When a segment's natural stagger would run past the answer it compresses between the
   cued points.
3. The zoom is the last `zoom_seconds` of the shot, a slow push whose target rect is measured from
   the built page; it tracks the card's scrolled position and ends at the cut.

### Redaction (the rule `check` enforces)

Every string that can reach the screen — all user rows, all assistant rows, every tool status line,
the card labels and captions, the model pill — is passed through `redact`, and the shot is rejected
when redaction would change anything:

- prefixed keys: `sk-…`, `pk-…`, `rk-…`
- AWS access key ids: `AKIA` + 16 chars
- GitHub tokens: `ghp_`/`gho_`/`ghu_`/`ghs_`/`ghr_` + 20 chars
- Slack tokens: `xoxb-`/`xoxa-`/`xoxp-`/`xoxr-`/`xoxs-` …
- GitLab personal access tokens: `glpat-…`
- JWTs: `eyJ…` three-part tokens
- keyed assignments: `api_key: …`, `token = …`, `password: …`, `authorization: …` (case-insensitive)
- `Bearer …` header values
- long hex secrets: 32+ hex digits (a 24-char document id survives; a 32-char digest does not)

The rules are anchored, so ordinary words, numbers and file paths never match. `layers()` applies
the same redaction defensively, but the gate stops the shot first.

### The full list of plan-gate rejections

See `NEGATIVE.md` — each rule was verified against the real gate (`plan.py`), not by inspection.

## The page side

`dashboard.js` registers `S.scenes.dashboard` with `build`/`frame`/`snapshot`. The whole picture is
a pure function of `t`: no `Math.random`, no timers, no `Date`, no CSS animation — the spinner's
rotation and the caret's blink are functions of `t`, so frames can be captured in any order. It is
DOM and CSS only, so it renders identically on the `gpu` and `cpu` profiles.

- The interface is built at a fixed design size (1744×600) and scaled to fit the slot's width, so
  the same layer works in `top` and `lower` layouts. All interface text is 20 px or larger in the
  design, so it stays legible at 1080p before any zoom.
- The recreated page uses the dashboard's own tokens: surfaces `#13141b`/`#16171f`, borders
  `rgba(255,255,255,.10)`, text `#ffffff`/`#e5e7eb`/`#9ca3af`, purple `#4F1985`→`#a86bf5`, success
  `#34d399`, 18–20 px radii, the user bubble's purple gradient, the assistant card's radial tint,
  the tool row's check-circle and `Finished` pill, the composer's `Enter to send` hint and gradient
  send button, and the `.chat-steps-summary` pill for truncated runs.
- The transcript stays pinned to the newest revealed item (offsets are measured once at build and
  eased per event), exactly like the live page's auto-scroll, and it never jitters: item heights are
  fixed from the first frame (the answer card is laid out at its full size before the words appear).
- The zoom is a transform of the inner window (scale + translate around the card's measured rect,
  clipped by the window), so the core stage engine knows nothing about it.
- `snapshot(live)` returns a clone of the node with its current inline state, which is what a
  `cross_dissolve` out of the shot needs to carry the picture away.
- JetBrains Mono is loaded from `skill/assets/fonts/` (served at `/assets/fonts/` by `stage.mjs`);
  if it fails to load the stack falls back to the stage's mono.

## Re-running the test film

```bash
cd skill/scripts
<render-venv-python> plan.py   ../../test/storyboard.json
<render-venv-python> timing.py ../../test/storyboard.json
<render-venv-python> sound.py  ../../test/storyboard.json
node skill/stage/stage.mjs test/stage.json shot.mp4 --web <distribution>/ui/web \
  --browsers ~/.sci/cache/playwright --ffmpeg <ffmpeg> --from 3 --to 7 --audio test/mix.wav
```

Speech is regenerated with `speech.py` and the voice environment (`AGSCI_VOICE_PYTHON`,
`AGSCI_KOKORO_MODELS`, `AGSCI_TTS_ENGINE=kokoro-onnx`).
