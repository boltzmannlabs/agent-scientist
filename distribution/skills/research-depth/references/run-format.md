# Run format

Every file handed to a backend command is one JSON object, except the findings, which are Markdown.
A free-text field is one sentence or short paragraph of at most 800 characters. Paths are absolute.

## `baseline.json`: `baseline <run> <file>`

```json
{"known": "H05L05 reaches an interface confidence of 0.88, and nothing higher has been predicted in this project.",
 "sources": ["/home/me/.sci/workspace/outputs/ipsae_H05L05.csv"]}
```

`known` is required. `sources` lists the files opened to confirm it.

## `plan.json`: `begin <run> <file>`

```json
{"hypothesis": "Building the next round on the interface residues of H05L05 raises the interface confidence above 0.92.",
 "method": "Design ten candidates seeded with the H05L05 interface, then predict each complex with PD-L1.",
 "serves": "It tests whether the interface residues, not the scaffold, carry the score.",
 "builds_on": "baseline",
 "kind": "target"}
```

| Field | Holds |
|---|---|
| `hypothesis` | What the experiment will show if the idea is right |
| `method` | The tool or workflow, written so someone else could repeat it |
| `serves` | How it sharpens the charter question |
| `builds_on` | `baseline`, or the id of the experiment it builds on. After a decision it must be the experiment that decision named. |
| `kind` | `target` measures the charter target; `analysis` informs the next design and also needs `question` |
| `criterion` | Optional: in your words, what would count |
| `question` | For `analysis`: the question it answers |

## `result.json`: `finish <run> <experiment> <file>`

A numeric target:

```json
{"value": 0.913, "unit": "ipSAE",
 "evidence": [{"path": "/abs/path/scores.csv", "locator": "csv:candidate=H07L07:A_B_max_ipSAE", "kind": "score"}],
 "learned": "Seeding on the interface residues raised the best score from 0.88 to 0.91.",
 "caveats": "Predicted complex only; no binding was measured."}
```

Do not write `outcome`: the gate judges it. `value` must equal what the locator reads.

A checklist target:

```json
{"checklist": {"Three candidates score above 0.90": {"met": true, "evidence": "/abs/path/scores.csv",
                                                      "note": "rows 3, 7 and 9"}},
 "learned": "Three of ten candidates cleared 0.90."}
```

Every condition of the charter needs an answer, and a met condition needs a file.

An analysis experiment:

```json
{"outcome": "learned",
 "evidence": [{"path": "/abs/path/contacts.csv"}],
 "learned": "Six residues on loop H3 make every contact closer than 4 Å."}
```

Inconclusive, for any kind of experiment:

```json
{"outcome": "inconclusive", "blocker": "Prediction job 8f21 failed twice with an input error.", "evidence": []}
```

### Locators

| Locator | Reads |
|---|---|
| `csv:rows` | number of data rows |
| `csv:rows:<column>=<value>` | number of rows whose column equals the value |
| `csv:row[<n>]:<column>` | data row n, counting from 1 |
| `csv:<column>=<value>:<value column>` | first row whose column equals the value |
| `csv:<column>~<text>:<value column>` | first row whose column contains the text |
| `json:<pointer>` | the value at a JSON pointer inside the file |

Evidence files must exist. A file named like a credential (`.env`, `auth.json`, `credentials.json`,
`token.json`) is never accepted.

## `decision.json`: `decide <run> <experiment> <file>`

```json
{"decision": "go_deeper",
 "reason": "The score rose by 0.03 on the same scaffold, so the interface carries it.",
 "next": "Seed on the three highest-contact residues only and predict twelve candidates."}
```

| Decision | When | Also needs |
|---|---|---|
| `go_deeper` | The result supports the idea and the next layer is clear | `next` |
| `follow_up` | This experiment calls for one specific check | `next` |
| `revise` | The evidence changed the hypothesis | `hypothesis` |
| `reject` | The idea is falsified | |
| `stop_blocked` | Something outside the run blocks the next step | |

## `steer.json`: `apply-steer <run> <file>`

```json
{"steer": "S02",
 "summary": "Raised the target from 0.92 to 0.95 and allowed four more experiments, as asked.",
 "changes": {"target": {"metric": "ipSAE", "operator": ">=", "value": 0.95},
             "budget": {"experiments": 10, "consecutive_misses": 3}}}
```

`changes` replaces whole charter fields. The fields that can change are `question`, `edge`,
`baseline`, `target`, `evidence_required`, `allowed`, `budget` and `evidence_kind`. The user's
message decides; without it nothing changes.

## The charter

| Field | Holds |
|---|---|
| `question` | The one question of the run |
| `edge` | `strongest_known` and `not_shown_yet` |
| `baseline` | A metric, its value and its source; or nothing, when the run establishes it |
| `target` | A metric, an operator and a value; or a `checklist` of conditions |
| `evidence_required` | What every result must carry |
| `allowed` | `tools`: the tools the run may use, or empty for any tool this profile has. `jobs`: `ask` or `budget` |
| `budget` | `experiments` and `consecutive_misses` |
| `evidence_kind` | `computational` or `experimental` |

## What the gate does

| Moment | The gate |
|---|---|
| Before an experiment | Requires the baseline stated, the run running, nothing open, no decision pending, every steer applied and budget left |
| On `finish` | Checks that the evidence exists, reads the value back, and judges hit or miss |
| A repeated measurement | Refused: the same value read from the same place as an earlier experiment is not a new result |
| Target met | Records `stop_target`; the run is `completed` |
| Misses in a row reach the charter's limit | Records `stop_misses`; the run is `stopped` |
| Budget spent | Records `stop_exhausted`; the run is `exhausted` |
| `reject` | The run is `rejected` |
| `stop_blocked` | The run is `blocked` |
| A steer moves the target | Results already recorded stay as they are; a hit judged against the old target does not count toward the new one |

## States

`running` goes to `paused` when the user pauses it and back when resumed. A run ends as
`completed`, `rejected`, `stopped`, `exhausted` or `blocked`. The user's resume works from `paused`,
`stopped`, `blocked` and from a `running` run that was interrupted. A steer reopens any run.
