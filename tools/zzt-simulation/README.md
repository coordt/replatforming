# ZZT simulation

Rebuilds the files in `docs/walkthrough/zzt/` with the real `rp-schema` code, and compares them with the committed ones.
It is how a fix from the [walkthrough's resolution plan](https://github.com/coordt/replatforming/issues/258) is checked.

Run it by hand, from anywhere in the repository.
It isn't part of CI, and takes about a minute:

```bash
uv run --project tools/rp-schema python tools/zzt-simulation/simulate.py
```

It builds the five stages, names every file that differs, and checks the walkthrough pages against the files.
The exit code is 1 if a file differs or a check fails.

| Option | What it does |
| --- | --- |
| `--write` | Replaces the committed files with the build |
| `--repos <folder>` | Also rebuilds `current_state.yaml` from the reports. The folder holds the six ZZT repositories. |
| `--keep <folder>` | Copies the builds to a new folder, to look at or to diff |

Without `--repos`, discovery starts from the committed `current_state.yaml`, minus what `rp-schema extract` adds to it.
The ZZT repositories aren't in Git.
Use `--repos` when you change a report or `build_current_state.py`.

## When you build something the simulation patches in

Each patch names the issue that removes it, so search this folder for the issue number.

1. Build the issue in `rp-schema`, `reference/` or `skills/`.
2. Delete its patch here.
3. Run the simulation.
4. If a file differs, find out why.
   If the new file is right, run it again with `--write`, correct the page, and explain the difference in the PR.
   A difference nobody can explain fails the PR.

A patch for an issue outside the plan, such as #189 or #214, stays until that issue is built.

## What is here

- `build_<stage>.py` builds a stage.
  Each one runs the stage before it first.
- `verify_<stage>.py` checks a page and its files.
  The numbers in it come from the page, so change both together.
- `catalog_patch.py` and `rules_patch.py` hold the larger patches.
- `lookups.py` puts the fingerprints in the findings, and looks up finished checks whose inputs changed.
- `discovery_inputs.py` prepares what discovery starts from, including the synthetic answers.
- `reports-as-found/` holds the six reports that the answers changed, as the investigators left them.
- `schedule.py <folder>/zzt` prints the dates and the longest path of a planning build that `--keep` saved.

Evidence that was written by hand has one copy, in `docs/walkthrough/zzt/`.
Edit it there.
`HAND_WRITTEN` in `simulate.py` lists those files.
