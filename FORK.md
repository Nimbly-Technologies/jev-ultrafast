# Nimbly fork of jev-ultrafast

`nimbly` is this fork's default branch. `main` mirrors
[browser-use/jev-ultrafast](https://github.com/browser-use/jev-ultrafast) and is never committed to. To update,
merge `upstream/main` into a branch off `nimbly` and merge that PR with a merge commit, not a squash: a rebase would
need a force push, and a squash loses the merge base. Upstream's `AGENTS.md` rules still apply:
no site-specific plans, no hardcoded field values, never retry a browser mutation, tests stay offline.

The fork exists to drive the Nimbly web-admin QA suite (`Nimbly-Technologies/qa`, `web-admin-jev/`).
Everything site-specific lives there, not here.

## What diverges, and why

Each change has an offline unit test or a browser guard check (`scripts/check_guards.py`, 39 checks).

### Offered upstream

| Change | Why | Upstream |
| --- | --- | --- |
| Password fields observable, values masked everywhere the page is serialised; `JEV_SECRETS` vault matched on the exact label (ignoring case and a trailing `*` or `:`); a password field with no stored entry takes its value from the goal; a field with no value anywhere stops the run as blocked, naming the likely cause | Stock jev cannot log in anywhere; the secret never reaches a model, trace or history, and `Password` never fills `Confirm password` | [#123](https://github.com/browser-use/jev-ultrafast/pull/123) |
| `WAIT` returns once the page has changed and the network is quiet (`JEV_WAIT_TIMEOUT` 3 s of quiet, `JEV_WAIT_MAX` 15 s cap); in-flight fetch/XHR and a started navigation count as busy; limits read when a WAIT runs | A 100 ms tick burned one model call per tick on a slow redirect, then the policy wandered | [#124](https://github.com/browser-use/jev-ultrafast/pull/124) |

### Taken from upstream pull requests

Ported while still open upstream. Drop the row once upstream merges it and the fork merges it.

| Change | Why | Upstream |
| --- | --- | --- |
| The stale-retry TYPE_TEXT cache is keyed by element and document (`node`, `page_key[0]`), not only by the helper input | Two same-labeled fields build identical helper input, so a value generated for one was typed into the other after a stale retry | [#197](https://github.com/browser-use/jev-ultrafast/pull/197) (ported by hand: the fork's cache also handles `NoFieldValue`) |
| `NEXT_ACTION` tells the policy to scroll for a control that is not offered rather than choose BLOCKED | With a scroll offered, the policy still ended runs BLOCKED when the control it needed sat below the fold | [#195](https://github.com/browser-use/jev-ultrafast/pull/195) |

### Not offered (a design choice upstream may not want, or already proposed there by others)

| Change | Why |
| --- | --- |
| Raw CDP client (`cdp.py`) replaces browser-harness; the agent owns a window, not a background tab | One WebSocket, no daemon, optional SSH tunnel (`CDP_SSH`); an occluded tab gets ~2 animation frames/s (0 headless), freezing menus mid-fade |
| `CDP_URL` may be a `ws://` browser WebSocket, `CDP_TOKEN` is sent as a bearer token, a `/json/version` 404 falls back to `/devtools/browser`; `JEV_FOCUS_EMULATION=0` skips focus emulation | Drive an everyday Chrome through an extension relay or the chrome://inspect switch, which have no `/json` endpoints; focus emulation made Chrome detach the extension's debugger on a login page |
| `Agent(browser=...)`, `pursue(goal)`, `act(instruction)`; `act()` frames its instruction with single-step rules (`STEP`) | A test interleaves goals with its own checks on one page; under the multi-step rules the policy refused a plainly visible Save button because other required fields "looked empty" |
| Step, model-call and wall-clock budgets; stop reasons; `diagnose()` | A wandering run must not spend unbounded money, and a flake must say why it stopped |
| A step that quotes a value for a password field types that value, not the stored secret | Creating a user must never hand it the QA account's own password |
| Retries: an invalid TypeSafe answer or unparseable text-helper value once; 408, 429, every 5xx and dropped connections up to 4 times with backoff | Nothing has executed while a model call is in flight; a Cloudflare 520 failed two CI steps (upstream [#73](https://github.com/browser-use/jev-ultrafast/pull/73) covers some of this) |
| A refused target (covered by a toast, moved, page navigating) waits for the page to change before the next model call | The same refused choice burned a 6-call budget in 2-3 s |
| Scripted clickable elements: the outermost `cursor: pointer` element, and anything with an `onclick` property (React sets one for every `onClick`), observed as buttons; a scripted menu nested in its trigger split into its items | Cards, tiles, avatars, section headers and hover-menu items were invisible (upstream [#22](https://github.com/browser-use/jev-ultrafast/pull/22)/[#24](https://github.com/browser-use/jev-ultrafast/pull/24) cover part of this) |
| Off-screen controls offered (marked `offscreen`, at most 80, nearest first) and scrolled to the middle before input; pages that scroll a container, not the window, are scrollable | Stagehand reaches any target; a Save button above the fold was BLOCKED |
| A control with no accessible name is named from the short visible text beside it, with its role appended: `Enforce Check-Out (button)`, `Dark mode (switch)`, `Site A (trash button)`. Up to 5 ancestors; below a row or card, text in other controls and punctuation-only separators are skipped and the nearest text wins (after the control when the group starts with a control, before it otherwise); a table row gives its first cell, a card (`li`, `article`, an enclosing control) its text or its first piece past 80 characters, a header or empty row nothing; never past a form, dialog, section, table or landmark; hidden helper text never counts. An icon name only when the markup states one (`data-icon`, then a library class such as `lucide-trash-2`, `fa-trash`, `glyphicon-pencil`, then a class such as `deleteIcon`), never a hashed or style class. The stale-action guard compares the derived name too | A bare `<div onClick>` toggle and every icon-only edit/delete button read "button", so the policy could not tell six switches apart. The suffix keeps a derived name from exactly matching a `JEV_SECRETS` label |
| A select-style combobox (react-select) reports the choice it displays; a pixel-wide input is pressed through its visible container | The model saw every chosen dropdown as empty, and the 2 px input could not be hit |
| Open dialogs' text is read first | A long table behind a modal crowded the dialog out of the 6000-character budget |
| `Browser.goto/run/click_at/press/insert_text/screenshot`, `isolated_context()`, `JEV_VIEWPORT` | The deterministic escape hatch a test uses for steps it already knows, per-test isolation, the suite's 1280x800 viewport |
| `AndroidDevice` (`jev_ultrafast/android.py`, extra `android`): an Android screen as a page, so `Agent(browser=AndroidDevice(serial))` drives a phone over ADB with the same policy. The uiautomator2 accessibility tree becomes the indexed action space; adds BACK and SCROLL controls; a screen is named by its top heading | Drive audit-lite on a device the way the suite drives web-admin; a screen read takes 140-220 ms against 1-2 s for `uiautomator dump` |

## API added for tests

```python
from jev_ultrafast import Agent
from jev_ultrafast.browser import Browser, isolated_context

page = Browser("https://example.com")            # own window, default (shared) context
agent = Agent(browser=page)                       # attaches; close() leaves the page open
agent.act("Click the Add Site button")            # exactly one action; waits/scrolls do not count
outcome = agent.pursue("Open the newest report")  # until DONE / BLOCKED / budget; never raises for blocked
outcome["status"], outcome["reason"], outcome["usage"], outcome["diagnostics"]
page.run("(sel) => document.querySelector(sel).textContent", "h1")  # deterministic JS
page.close()                                      # also closes any window the page opened
```

`act()` returning `status == "done"` with `actions == 0` means the model judged the instruction already
satisfied and executed nothing. `diagnose()` reports repeated actions, URL revisits and no-change actions;
it never changes a run's outcome.

## Upstream status

Last checked 2026-12-31, merged up to `86e0096`. The four commits since #30 (2026-09-18) only touch the README,
certifi, Pillow, browser-harness (which this fork does not use) and a Dependabot config; agent code is unchanged.
Upstream's README now calls the repository the original experiment and points to ultrafast mode in
[Browser Use](https://github.com/browser-use/browser-use), so expect little further work there. #123, #124, #195 and
#197 are still open, so everything above is carried here. The maintainers' `codex/planner-loop` and `codex/state-action-hillclimb`
branches (last touched 2026-09-17) redesign the decision step into one joint operation/target choice. They are
not ported: their own READMEs report 2-3 of 20 supported completions at up to 3x the cost, and "general
reliability remains poor". To recheck:

```bash
git fetch upstream && git log --oneline nimbly..upstream/main
gh pr list -R browser-use/jev-ultrafast --state merged --limit 5
```
