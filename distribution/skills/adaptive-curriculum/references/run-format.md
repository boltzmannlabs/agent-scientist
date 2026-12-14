# Curriculum Run Format

Every file handed to `curriculum_backend` is one JSON object. Short titles are at most 200
characters; free-text fields (`goal`, `objective`, `criterion`, `why`, `summary`, `rationale`,
`next_direction`, `blocker`) are at most 1600 characters. Paths should be absolute.

## `subgoal.json`: `propose <run> <file>`

```json
{
 "title": "Generate baseline peptide scaffolds",
 "objective": "Produce 12 diverse linear peptide sequences (12-20 aa) as a starting pool.",
 "criterion": "At least 10 valid sequences saved with physicochemical property summaries.",
 "why": "Establishes the initial baseline distribution before filtering for cationic amphipathic anticancer motifs.",
 "builds_on": "start"
}
```

| Field | Holds |
|---|---|
| `title` | Short name for the subgoal (at most 200 characters) |
| `objective` | Concrete work this subgoal performs |
| `criterion` | How the judge will decide whether this subgoal succeeded |
| `why` | How this subgoal bridges from the current state toward the overall goal |
| `builds_on` | Optional: `start` or an earlier subgoal ID (defaults to the most recent subgoal, or `start`) |

## `execution.json`: `complete <run> <subgoal_id> <file>`

Normal completion:

```json
{
 "summary": "Generated 12 candidate peptides and computed net charge, hydrophobicity, and amphipathicity.",
 "artifacts": [
  {
   "path": "/abs/path/outputs/curriculum/20261214-140000-ab12/artifacts/s01_candidates.csv",
   "note": "12 sequences with computed physicochemical descriptors"
  }
 ]
}
```

Inconclusive execution:

```json
{
 "outcome": "inconclusive",
 "blocker": "Peptide structure prediction job requires user approval under jobs='ask'.",
 "summary": "Prepared FASTA inputs for top 4 candidates; paused awaiting submission approval.",
 "artifacts": []
}
```

Artifact files must exist on disk. Private files (`.env`, `auth.json`, `credentials.json`,
`token.json`, `.ssh/`, `.gnupg/`, `.aws/`) and symlinks resolving to them are rejected.

## `judgment.json`: `judge <run> <subgoal_id> <file>`

```json
{
 "verdict": "passed",
 "rationale": "All 12 sequences are valid and 4 show strong cationic amphipathic character (+4 to +6 charge) suited for membrane-active anticancer peptides.",
 "winners": [
  {
   "candidate": "PEP_04",
   "reason": "Net charge +5, balanced hydrophobic moment, zero hemolytic motif flags.",
   "artifact": "/abs/path/outputs/curriculum/20261214-140000-ab12/artifacts/s01_candidates.csv"
  }
 ],
 "rejected": [
  {
   "candidate": "PEP_09",
   "reason": "Net charge -1 and low hydrophobic moment; unlikely to target anionic cancer membranes."
  }
 ],
 "next_direction": "Mutate around PEP_04 and PEP_07 to optimize selectivity and predicted stability."
}
```

| Verdict | Meaning | Requires `next_direction` when budget remains |
|---|---|---|
| `passed` | Subgoal criterion met; advance to a tighter subgoal | Yes |
| `partial` | Partial progress; refine or address gaps in the next subgoal | Yes |
| `failed` | Subgoal did not succeed (or inconclusive step failed); pivot next | Optional |
| `accomplished` | Final goal is satisfied with verified artifacts on disk | No (ends run as `accomplished`) |
| `stop_blocked` | External blocker stops the run | No (ends run as `blocked`) |

An `inconclusive` subgoal can only be judged `failed` or `stop_blocked`.

## `steer.json`: `apply-steer <run> <file>`

```json
{
 "steer": "ST01",
 "summary": "Raised subgoal budget from 6 to 10 and approved jobs inside budget, as requested.",
 "changes": {
  "budget": {"subgoals": 10, "consecutive_failures": 3},
  "jobs": "budget"
 }
}
```

Only `goal`, `budget`, and `jobs` may appear in `changes`.

## Gate rules and states

- States: `running`, `paused`, `accomplished`, `stopped`, `exhausted`, `blocked`.
- Proposing requires `state == "running"`, no open subgoal, no unjudged subgoal, no pending steer,
  and remaining budget (`budget_left > 0`).
- Consecutive `failed` verdicts reaching `budget.consecutive_failures` close the run as `stopped`.
- Using all `budget.subgoals` without `accomplished` closes the run as `exhausted`.
- `/curriculum resume` resumes `paused`, `stopped`, `blocked`, or an interrupted `running` run.
- `/curriculum steer` reopens any run.
