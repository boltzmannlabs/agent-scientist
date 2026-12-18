# `/explain_video` script protocol (protocol `sci-explainer/2`)

For the agent that turns a finished SCI run, a chosen set of result files, or a paper into a short
research-explainer video. Read this whole file before writing anything. The plan gate
(`plan.py`) checks most of these rules; the rest need your eyes on the rendered frames.

## 0. The one rule

One question, answered by one piece of evidence, in the shortest time that respects the science.

## 1. What you write

In the output folder the `/explain_video` command created (it holds `evidence.json`):

1. `claims.json`: every number, name and conclusion the video will use, each pointing at the line of
   the result file that holds it (§8).
2. `storyboard.json`: the story, the narration, the shots and the cuts (§9).

Nothing else. You do not synthesize speech, render, or repair intermediate files by hand:

```
sci --run-module science_layer.explain_video_backend plan <storyboard.json>     # fix until it passes
sci --run-module science_layer.explain_video_backend film <storyboard.json> <output.mp4>
```

`plan` lists every problem at once and checks each claim against its file. `film` speaks the beats
with a local voice, times every cut to the spoken words, renders, and writes beside the video:
`<name>.vtt` captions, `<name>.contact-sheet.jpg`, and `verification.json`. Open the contact sheet
and the stills in `stills/` and look at them before you deliver. If a frame is wrong, change the
storyboard and run `film` again with a new output name. Finished videos are never overwritten.

Never rerun a scientific job, never type a number that is not in the ledger, never use a hosted
speech service. If a step fails, report the exact blocker and the partial outputs.

`film` ends with a `note:` line when the machine had too little graphics memory for the film at
full size. The renderer then draws the structures at a lower resolution, or in software, and the
film is still finished and checked; say so when you deliver the video. A structure that is missing
from the picture is never that note: it is a wrong frame, so look at the stills.

## 2. Read the science before writing a word

- Open every result file the evidence points to and type it by what is inside: a structure (chains,
  residue counts, ligands, per-residue confidence), a table (columns, numeric ranges), a metrics
  file, a trajectory, an image, a report. Chat text is a pointer to files, never the source.
- Choose the decisive evidence: the one artifact and the one number that answer the question. If
  there is none, say so instead of making a video.
- Compute derived numbers (ratios, differences, rankings) as `derived` claims with a formula. Never
  do arithmetic in your head.
- Separate failures. A scientifically meaningful negative result may get one beat. A plumbing
  failure (credits, HTTP errors, timeouts, an unavailable tool) never appears on screen or in the
  narration; it stays in the run report.
- Pick the richest artifact for each job: the complete complex over a partial one, the measured
  table over a summary.

## 3. Find the story

Write five lines in `story` before any narration:

- `question`: the scientific question in one sentence, with no tool names.
- `stakes`: what was uncertain, or what changes if it works.
- `travelling_fact`: the one takeaway every beat must advance.
- `conclusion`: the one or two sentences the video ends with, shown on the end card. At most 30
  words, with every number in the claims ledger. When the request recorded a conclusion the user
  chose, copy it word for word. If the result files contradict it, do not render: report what the
  files show instead. Say it as the last sentence of the last beat when the word budget allows; a
  conclusion that is only read holds the end card until it can be read, which lengthens the video.
- `next_step`: one concrete thing to do next.

Choose one angle and stay in it: discovery, comparison, mechanism, negative result, or method.

The film opens on its question and closes on its conclusion, and never announces either. The first
beat's narration asks `story.question`, or a shorter form of it, and the gate rejects a first beat
without a question. The words purpose, objective and aim, and phrases like "in this video", are
rejected anywhere in the narration or on screen: a viewer is shown the question, not told about it.

The narrator is neutral and speaks in the present tense about the run ("this run generated…").

## 4. Build the beat sheet

Beats are functions, not fixed scenes.

| Beat | Job | Required |
|---|---|---|
| `hook` | the question, on the best visual | yes, first |
| `approach` | how the question was tackled; only tools that produced artifacts shown later | optional |
| `evidence` | the decisive artifact and number | yes, 1 to 3 beats |
| `meaning` | why it matters: a derived comparison or a closer look | recommended from 30 s |
| `negative` | a meaningful negative result | at most one |
| `limit` | the one caveat that matters | yes |
| `next` | one concrete next step | yes, last |
| `limit_next` | the caveat and the next step in one beat | may close the video |

Budget, at about 2.3 spoken words per second:

| Preset | Beats | Spoken words | End-card hold |
|---|---|---|---|
| 15 s | 2 | 28–34 | 1 s |
| 30 s | 3–4 | 58–70 | 1.5 s |
| 60 s | 6–7 | 120–140 | 2 s |
| 90 s | 8–10 | 185–210 | 2 s |

Never pad and never rush. If the evidence only fills 20 seconds of a 30-second request, shorten
the narration and drop the optional beats; the preset you were given is fixed.

### Long films: 5 and 10 minutes

| Preset | Beats | Spoken words | Chapters | End-card hold |
|---|---|---|---|---|
| 5m | 10–14 | 600–720 | 4–8 | 3 s |
| 10m | 16–24 | 1250–1450 | 5–12 | 3 s |

A long film is an essay in chapters, not a short one stretched. The gate enforces the shape:

- every beat names its `chapter`; chapters run one after another;
- the first sentence of a chapter's first beat is its signpost, in 14 words or fewer ("To see
  what is new here, start with how an AI learns.");
- the last beat of a chapter ends with `pause` of 2 seconds or more, and usually holds a
  `statement` card;
- at least three `evidence` beats; a beat may run up to 20 seconds when spoken.

The rest is craft the gate cannot see. Do it anyway:

- open on the question in one short sentence, then one sentence that says what the answer rests on
  (a structure, a run, a measurement);
- put the analogy before the mechanism it explains, and say the mapping in one sentence ("Our swarm
  breaks symmetry in the same way");
- follow every technical term with a plain-language sentence ("In plain terms, each agent has a
  personality, a memory and a plan");
- give every number its baseline or its chance level in the same sentence;
- name the specific thing: the sample, the round, the candidate;
- tell failures and removals as events ("when we removed the board, no new law emerged");
- return to the hero molecule at every chapter turn;
- end by returning to the opening question; speak the conclusion as the last sentence.

The film opens on 3D, always. The dashboard, when the user asked for it, appears only in the beat
that says how the run went, and takes at most a fifth of the video.

## 5. Write the narration

- Write for the ear. Sentences of at most 20 words, one idea each, active voice, present tense.
- Cold open. Start on the question or on the finding. Never "In this video we will".
- One number per sentence, and at most one number for every 15 seconds of the preset. The gate
  counts the numbers the narration names from the ledger. A ratio or a percentage says what it is
  measured against, in the same sentence ("97% fewer than a search by connectivity alone").
- Speak numbers rounded to what matters ("zero point eight eight", "thirty-two") and show the exact
  figure on screen. Both forms live in the claim (`say` and `show`).
- Prefer a comparison to a bare figure when the comparison is the point ("more than four times the
  runner-up").
- Calibrate verbs to the evidence. `predicted` and `derived` claims take predicted, modelled,
  suggests. Only `measured` claims take measured or showed.
- The default narrator is a female voice at a measured narrator pace; `story.voice` and `story.speed`
  choose another.
- Respell identifiers for the voice in the beat's `say` map ("H05L05": "H five L five",
  "PD-L1": "P D L one") and write them normally everywhere else. The science vocabulary is respelled
  automatically the same way (CRISPR is said "crisper", Cas9 "cas nine", ΔG "delta G"); a `say` entry
  always wins when both would apply.
- Leave a short pause before the key number: end the previous sentence there.
- End each beat on a word worth cutting on.

Never in narration:

- plumbing: HTTP codes, credits, timeouts, job IDs, "backend", "schema", "API";
- camera or interface talk: "as you can see", "the chart shows", "the camera rotates";
- hype: revolutionary, groundbreaking, stunning, incredible;
- unsupported certainty: validated, proven, confirmed binding, demonstrated, unless the beat cites
  a `measured` claim;
- a SMILES or a sequence read out letter by letter: name it ("paracetamol", "variant five") and show
  it as a drawing or in a table. The gate rejects both, and any identifier without a `say` respelling.

On-screen text complements the narration. A headline is an editorial claim of at most six words.
A phrase of four or more words on screen (a card, an end-card line, a chart note) must not repeat
the narration word for word.

## 6. Direct the picture

Hierarchy: beat, then shots, then the cut. A beat is one spoken idea with one headline. A shot is
one visual on that idea; a beat may have several.

| Shot kind | What it shows | Needs |
|---|---|---|
| `structure` | a molecule on the full stage, with camera moves | `structure`, optional `focus`, `camera` |
| `structure_data` | the molecule on the left, a chart on the right | `structure`, `chart`, `camera` |
| `chart` | a chart on the full stage | `chart` |
| `number` | one large figure counting up | `claim`, `unit`, `label` |
| `scheme` | a reaction drawn with real structures: reactants, an arrow, the product | `reactants`, `product` |
| `table` | rows that appear in turn, one accented, one crossed out | `columns`, `rows` |
| `statement` | a short line on black, held through a pause between chapters | `text` (3 to 6 words) |
| `cards` | two to four short cards | `cards` (five words or fewer each) |
| `pipeline` | a flow of steps that appear in turn | `steps` (`name`, optional `sub`) |
| `end` | the end card with the conclusion | none; the text is `story.conclusion` |

Rules:

- A picture builds when its word is spoken and may then hold. Every structure shot still needs
  camera keys whose first and last key differ (angle, zoom or slide); the stage adds a very slow
  orbit so that a hold never looks frozen.
- Quiet by default: no captions are burned in (the `.vtt` file is delivered beside the video) and the
  stage shows only a small epistemic badge. `captions: "burn"` puts captions on screen; `chrome: true`
  adds the kicker and the provenance footer; `drift: true` brings back the faster camera drift.
- `pause` on a beat is the silence after it, in seconds (0.3 by default, up to 12). A `statement` shot
  last in a beat holds its line through that pause, the way the reference films place a card between
  chapters.
- `angle` is degrees around the structure, `zoom` 1 is the whole structure (1.2–1.4 is a medium
  shot, 1.8–2.2 a close-up), `slide` moves the camera target toward the shot's `focus` (0 to 1).
  A key's time is seconds, or a fraction of the shot when it is 1 or less.
- The first and last camera key of a structure shot must differ (the plan gate rejects a motionless
  camera). An orbit of roughly 10 degrees per second reads well; a side panel wants more than a hero
  shot.
- Change the scale by at least 1.5 times, or the angle by at least 30 degrees, between two shots of
  the same structure. Less than that reads as a jump cut.
- `layout` is `lower` (headline bottom-left over the visual) or `top` (headline above). A hook on a
  structure defaults to `lower`; everything else to `top`.
- Bars, numbers, cards and steps appear on a cue. Give each a word of the narration.
- The headline, captions and provenance are drawn for you. Do not repeat them in a shot.

### Small molecules

A structure may come from SMILES instead of a coordinate file. The pipeline generates a 3D
conformer and shows it ball-and-stick, drawn in the same material as the film's opening: ivory carbon,
coloured heteroatoms, and bonds that take the colour of the atom they leave. `highlights` names SMARTS patterns; each becomes a palette
that lights the matched atoms and dims the rest, and `palette` cues switch between them.

```json
"product": {"smiles": "CC(=O)Nc1ccc(O)cc1", "highlights": {"amide": "NC=O", "tracked": "[!#1]"}}
```

Give one SMILES, or a list of two to show a pair of reactants side by side. `zoom_fit` (default
1.8) enlarges a small molecule to fill the stage.

A `scheme` shot draws a reaction in 2D. Chart rows may carry a SMILES, which puts the structure
beside the bar's label.

```json
{"kind": "scheme",
 "reactants": [{"smiles": "Nc1ccc(O)cc1", "label": "4-aminophenol"},
               {"smiles": "C=C(C)OC(C)=O", "label": "isopropenyl acetate"}],
 "product": {"smiles": "CC(=O)Nc1ccc(O)cc1", "label": "paracetamol", "highlight": "NC=O", "note": "amide bond"}}
```

Compounds appear one after another from the start of the shot; a `show` cue with the compound's
label as its target places it on a word. `highlight` is a SMARTS on the product.

A `table` shot lists candidates. A row may be `lead` (accented) or `struck` (crossed out, for a
rejected candidate). Rows appear in turn; a `show` cue with the first cell as its target places one
on a word. Every number in a cell must be in the claims ledger.

```json
{"kind": "table", "columns": ["Solvent", "Base", "Temp", "Yield", "Score"],
 "rows": [{"cells": ["THF", "triethylamine", "20–30 °C", "64 %", "0.88"], "lead": true},
          {"cells": ["methanol", "none", "20–30 °C", "82 %", "0.40"], "struck": true}],
 "caption": "Condition sets, ranked · uncalibrated estimates"}
```

Show the chemistry. For a reaction, the scheme and the 3D product are the pictures; for a set of
candidates, a table or a chart with structures.

### Scene packs

More shot kinds come from scene packs. Each has its own reference with the exact storyboard schema;
read the one you need before you write the shot.

| Shot kind | What it shows | Reference |
|---|---|---|
| `cinema` | the opening: a cinematic 3D pass over the real molecule, built from its coordinates | `scenes-cinema.md` |
| `dashboard` | the session replayed as the dashboard, ending in a zoom into a card; only when the user asked | `scenes-dashboard.md` |
| `image` | an illustrative still that moves (push, pan, zoom, depth parallax), labelled "Illustrative" | `scenes-images.md` |
| `line`, `dot`, `scatter`, `matrix` | data from result files, read through series claims and drawn as the voice speaks | `scenes-data.md` |
| `interaction_map`, `pose_scores` | a ligand and the residues it touches; every pose on one score axis | `scenes-docking.md` |
| `pose` | the ligand inside its pocket in 3D: receptor cartoon, contact lines, each residue lighting on its word | `scenes-pose.md` |
| `cells` | an early embryo dividing, a labelled schematic in the material of the opening; never evidence | `scenes-cells.md` |
| `route`, `spectrum`, `tracks`, `lattice`, `panel` | reaction routes, spectra, sequence tracks, crystal lattices, result images | `scenes-areas.md` |

Rules that hold for every pack:

- every number on screen is read from a file the ledger points at, or is itself a ledger value;
- a pack's `check` rejects what it cannot ground; read its message and fix the storyboard;
- illustration is never evidence: invented artwork is labelled, and claims still come from files;
- a pack that loads a picture or a model hands its promise to the stage (`SciStage.util.loading`),
  so no frame is drawn before it has arrived.

A `table` carries its own visuals. A column may show an inline bar (`bar`), a heat tint (`heat`) or
a structure thumbnail drawn from the SMILES in its cells (`image`); the rows may glide into sorted
order on a word (`sort`); a column lights on its word (`focus`); and a closing row gives the mean of
named columns (`footer`), whose number must be in the ledger as a derived claim.

```json
{"kind": "table", "columns": ["Ligand", "Best pose", "Score"],
 "rows": [{"cells": ["CCO", "-1.696", "0.42"]}, {"cells": ["CC(=O)Oc1ccccc1C(=O)O", "-3.597", "0.88"], "lead": true}],
 "visual": {"Ligand": "image", "Best pose": "bar", "Score": "heat"},
 "sort": {"on_word": "better", "by": "Best pose", "order": "asc"},
 "focus": [{"on_word": "score", "column": "Score"}],
 "footer": {"label": "mean", "columns": ["Score"]}, "caption": "Predicted poses · uncalibrated"}
```

## 7. Cuts and transitions

### 7.1 Principles

1. Every cut lands on a spoken word. Name the word.
2. Cut on motion: leave a shot while its camera is still moving.
3. The picture leads its word by 0.25 seconds. Bars and numbers start 0.25 seconds before the number
   is spoken and land within 0.6 seconds.
4. Contrast adjacent shots: wide then tight, structure then data.
5. Accelerate into the decisive evidence, then slow down for the conclusion.
6. An expressive cut is punctuation, not decoration (§7.3).

### 7.2 Vocabulary

| Cut | Duration | It says | Use when |
|---|---|---|---|
| `hard_cut` | 0 | full stop | default: a new scale or angle on the same subject |
| `re_layout` | 0.6 s | "and also" | the molecule moves aside and a chart enters |
| `push_through` | 0.5 s | "specifically" | diving into a detail |
| `match_cut` | 0.45 s | "just like" | a bar travels on and becomes the next headline's underline |
| `split_slide` | 0.6 s | "versus" | a comparison |
| `whip_pan` | 0.4 s | new chapter | a fast change of scene |
| `rack_focus` | 0.45 s | attention shift | from chart to molecule |
| `cross_dissolve` | 0.9 s | time passing | the default between chapters; the old picture is gone before the new one can be read |
| `handover` | 1.3 s | automatic after a `dashboard` shot with a `zoom` | the zoom into the card carries on: the dashboard grows past the camera while the next picture opens out of the card |

### 7.3 Budget and defaults

Expressive cuts are `push_through`, `match_cut`, `split_slide` and `whip_pan`.

| Video | 15 s | 30 s | 60 s | 90 s |
|---|---|---|---|---|
| Allowed | 1 | 2 | 4 | 6 |

| From, to | Default cut |
|---|---|
| hook, evidence | `cross_dissolve` on the candidate's name, then a `re_layout` when a chart enters |
| a new idea or a new scale on the same subject | `hard_cut` |
| evidence, meaning | `match_cut` on the leading bar |
| anything, the last beat | `cross_dissolve` |
| inside the last beat | `cross_dissolve` on "next", and again on the last word for the end card |

A video with no expressive cut is fine. Do not exceed the budget.

### 7.4 Sound

Speech is normalised to −15 LUFS by the pipeline. Showy cuts get a soft breath of air, a landing
number a light tick, and the end card a low swell, all synthesised by the pipeline. There is no
music.

## 8. `claims.json`

```json
{"claims": [
  {"id": "ipsae_h05", "label": "ipSAE interface score, PD-L1 with the H05L05 heavy chain",
   "value": 0.875871, "unit": "ipSAE", "say": "zero point eight eight", "show": "0.876",
   "source_file": "/abs/path/ipsae_H05L05.csv",
   "locator": "csv:npz_file_path~pae_1_model_0:A_B_max_ipSAE", "epistemic_status": "predicted"},
  {"id": "ratio", "label": "leader's score over the runner-up's", "value": 4.4475, "say": "more than four times",
   "show": "4.4×", "formula": "ipsae_h05 / ipsae_h18", "inputs": ["ipsae_h05", "ipsae_h18"],
   "epistemic_status": "derived"}
]}
```

| `epistemic_status` | Meaning |
|---|---|
| `observed` | read straight from the run's own output files (counts, identifiers) |
| `measured` | an experimental measurement |
| `predicted` | a model's output |
| `derived` | computed from other claims; needs `formula` and `inputs` |
| `limitation` | a caveat of the study |
| `next_step` | what to do next |

`locator` tells the plan gate where to confirm the value:

| Locator | Reads |
|---|---|
| `csv:rows` | number of data rows |
| `csv:rows:<column>=<value>` | number of rows whose column equals the value |
| `csv:row[<n>]:<column>` | data row n, counting from 1 |
| `csv:<column>=<value>:<value column>` | first row whose column equals the value |
| `csv:<column>~<text>:<value column>` | first row whose column contains the text |
| `json:<pointer>` | the value at a JSON pointer inside the file |
| `pdb:chains` | residue count per chain, as `{"A": 115, "B": 116}` |
| `pdb:chain:<id>` | residue count of one chain |
| `text:<regex>` | the first capture group of the regex must equal the value |

`limitation` and `next_step` claims need only a `source_file`.

## 9. `storyboard.json`

A beat's `transition_out` is the cut into the next beat. Every shot after the first in a beat has
its own `enter`. This is a complete 30-second storyboard:

```json
{
  "protocol": "sci-explainer/2",
  "preset": "30s",
  "style": "documentary",
  "story": {
    "question": "Can an AI pipeline design an antibody that binds PD-L1?",
    "stakes": "Candidates are easy to generate; a credible binding pose is the hard part.",
    "travelling_fact": "H05L05 leads the predicted binders",
    "conclusion": "H05L05 is the strongest predicted binder, and binding is still unmeasured",
    "next_step": "Simulate the H05L05 complex, then test binding experimentally."
  },
  "provenance": ["heavy_H-3.csv", "ipsae_H05L05.csv"],
  "credit": "Predicted complex · AlphaFold2-Multimer rank 1 · not experimentally validated",
  "structures": {
    "fab": {
      "file": "/abs/path/rank_001.pdb",
      "palettes": {
        "neutral": {"A": "#6f7d95", "B": "#7f8da6", "C": "#8d9bb0"},
        "chain": {"A": "#7f8da6", "B": "#338ced", "C": "#e76624"}
      },
      "default_palette": "neutral",
      "focus": {"interface": {"a": "A", "b": "B", "within": 5.5}},
      "legend": [{"label": "PD-L1 antigen", "colour": "#7f8da6"},
                 {"label": "Heavy chain", "colour": "#338ced"},
                 {"label": "Light chain", "colour": "#e76624"}]
    }
  },
  "charts": {
    "ipsae": {
      "title": "Interface confidence · ipSAE score, PD-L1 with heavy chain",
      "max": 1, "decimals": 3, "ticks": ["0", "0.5", "1.0"],
      "rows": [{"label": "H05L05", "claim": "ipsae_h05", "lead": true},
               {"label": "H18L18", "claim": "ipsae_h18"},
               {"label": "H17L17", "claim": "ipsae_h17"}],
      "callouts": [{"html": "<b>4.4×</b> leader over runner-up", "claim": "ratio"}],
      "note": "Predicted complex · AlphaFold2-Multimer, rank 1"
    }
  },
  "beats": [
    {"id": "B1", "function": "hook", "layout": "lower",
     "narration": "Could an AI design an antibody that grabs PD-L1? This run generated thirty-two candidates. One stands out.",
     "say": {"PD-L1": "P D L one"},
     "claims": ["candidates"], "headline": "Antibodies designed by AI",
     "shots": [{"kind": "structure", "structure": "fab",
                "camera": [[0, {"angle": -25, "zoom": 1.15, "slide": 0}], [1, {"angle": 12, "zoom": 1.3, "slide": 0}]]}],
     "cues": [{"on_word": "antibody", "action": "palette", "to": "chain"}],
     "transition_out": {"type": "hard_cut"}},
    {"id": "B2", "function": "evidence", "layout": "top",
     "narration": "H05L05 docks onto PD-L1 with an interface confidence of zero point eight eight.",
     "say": {"H05L05": "H five L five", "PD-L1": "P D L one"},
     "claims": ["lead", "ipsae_h05"], "headline": "H05L05: strongest predicted interface",
     "shots": [
       {"kind": "structure", "structure": "fab", "focus": "interface",
        "camera": [[0, {"angle": 30, "zoom": 1.12, "slide": 1}], [1, {"angle": 48, "zoom": 1.2, "slide": 1}]]},
       {"kind": "structure_data", "structure": "fab", "chart": "ipsae", "focus": "interface",
        "enter": {"type": "re_layout", "on_word": "docks"},
        "camera": [[0, {"angle": 48, "zoom": 1.12, "slide": 0.85}], [1, {"angle": 100, "zoom": 1.22, "slide": 0.85}]]}],
     "cues": [{"on_word": "zero", "action": "count", "target": "ipsae/H05L05"},
              {"on_word": "eight", "action": "count", "target": "ipsae/H18L18"},
              {"on_word": "eight", "action": "count", "target": "ipsae/H17L17"}],
     "transition_out": {"type": "match_cut", "match": {"from": "ipsae/H05L05", "to": "headline"}}},
    {"id": "B3", "function": "meaning", "layout": "top",
     "narration": "That's more than four times the runner-up, a clear winner on predicted binding.",
     "claims": ["ratio", "ipsae_h18"], "headline": "Four times the runner-up",
     "shots": [{"kind": "chart", "chart": "ipsae"}],
     "cues": [{"on_word": "four", "action": "show", "target": "ipsae/0"}],
     "transition_out": {"type": "cross_dissolve"}},
    {"id": "B4", "function": "limit_next", "layout": "lower",
     "narration": "It's still a prediction, not a measured binder. Next: simulate the complex, then test it in the lab.",
     "claims": ["pred_only", "next_md"], "headline": "A prediction, not a binder",
     "shots": [
       {"kind": "structure", "structure": "fab",
        "camera": [[0, {"angle": 100, "zoom": 1.45, "slide": 0.5}], [1, {"angle": 125, "zoom": 1.12, "slide": 0}]]},
       {"kind": "pipeline", "enter": {"type": "cross_dissolve", "on_word": "Next"},
        "steps": [{"name": "Simulation", "sub": "the H05L05 complex"}, {"name": "Lab test", "sub": "binding to PD-L1"}]},
       {"kind": "end", "enter": {"type": "cross_dissolve", "on_word": "lab", "at": "end"}}]}
  ]
}
```

Fields:

- `preset` and `style`: `15s`, `30s`, `60s` or `90s`; `editorial`, `documentary` (the default) or
  `energetic`.
- `kicker`, `status`, `provenance`, `credit`: the persistent chrome. `status` is the epistemic badge,
  for example `Computational prediction` or `Measured data`.
- `structures`: one entry per coordinate file. `palettes` colour chains by ID (`"*"` for all);
  a `palette` cue switches between them. `focus` names an interface between chain `a` and chain
  `b`. `legend` is shown under the molecule in a `structure_data` shot.
- `charts`: bars in a `chart` shot. Each row's `value` comes from its claim. `lead` marks the bar
  that carries the story. A row's `smiles` adds its structure beside the label.
- `beats[].claims`: every claim the beat's narration or headline relies on.
- `cues`: `palette` (`to`: a palette name), `count` (`target`: `<chart>/<row>` for a bar),
  `show` (`target`: `<chart>/<n>` for the n-th callout, a card's text, a step's name).
- `enter` and `transition_out`: `type`, and the `on_word` they land on. `at: "end"` cuts at the end
  of the word; `at: "word"` lands exactly on it. Without `on_word`, the cut into a beat leads the
  beat's first word.
- `match_cut` needs `match`: `from` is `<chart>/<row>`, `to` is `headline`.

## 10. Look at the frames

The gate cannot see. After `film`, check in the contact sheet and the stills:

- the molecule fills its space, sits on the right side in a `lower` layout, and is never cut off at
  an awkward place;
- colours match the legend and the palette cue fires on its word;
- no text overlaps other text or the molecule's centre;
- the bar that matches into the next headline starts and ends where expected;
- every number on screen equals its ledger value;
- the end card shows the conclusion word for word and stays long enough to be read;
- statement cards hold through their pause and can be read at a glance.

## 11. Style presets

| Preset | Feel | Cuts | For |
|---|---|---|---|
| editorial | clean, calm | hard cuts, re-layouts, dissolves | papers and formal reports |
| documentary | confident, flowing | adds match cuts and push-throughs | the default |
| energetic | fast, bold | adds whip pans and split slides | demos and social |
