# Verifying a change before calling it done

> Extracted from `AGENTS.md` so it is not loaded on every turn. Read this before reporting a change as finished.
>
> `AGENTS.md` remains authoritative on any disagreement.

A passing gate shows that the gate ran on the input it was given. It does not show that the change works for a reader. This page maps each kind of change to the check that exercises it, and to what that check does not cover.

## Check by change type

| Change | Run | What it does not show |
|---|---|---|
| Any note, README, or `llms.txt` entry | `make all > /tmp/all.log 2>&1; echo $?` | That the prose is correct. Tier, environment, and neutrality are judged by a reader |
| New or moved link, renamed heading | `make links`, `make anchors`, `make cross-repo` | That a sibling repository still carries the string this repository cites. `make cross-repo-external` fetches it (network) |
| Translation or switcher | `make i18n-check`, `make switcher-check` | That the translation reads naturally |
| Diagram | `python3 tools/build_diagrams.py --check`, then open the exported PNG | A parsed `.drawio` is not a rendered one. Read the image, with the `@2x` export downscaled first |
| Script under `examples/` | Run it, in the reader's account, in a disposable environment | Anything the offline gates report. `cfn-lint` and `shellcheck` do not run the script |
| Gate, hook, or validator | Feed it an input it must reject and see it fail, then run the normal case | A gate that has only ever passed. See the `.PHONY` and one-break-per-gate tests in `make test` |
| Immutability feature | Do not run. Ask first. See `AGENTS.md` | |

## Rules for running

- Write the log to a file and read `$?` first. `make all | tail` returns the status of `tail`.
- When a check fails, fix the cause and rerun the same check. Do not loosen the check.
- Rerun `make all` after the final edit, not before it.
- A check that needs billing or an irreversible operation is outside this page. Get approval first.

## Reporting

State three things separately:

1. The checks that ran, with their exit status or counts.
2. The checks that did not run, and why (no environment, needs approval, tool not installed).
3. If no check exists for the change, what would be needed to test it.

"The gates passed" is not the same as "it works". A script under `examples/` that has not been run in an account is untested, whatever the linters say.
