# Slatewright

<p align="center"><img src="docs/assets/production-orchestrator-hero-banner.png" alt="Slatewright — Production coordination and preflight" width="100%"></p>

[Wright Family](https://github.com/jamesltr0701-cell/Wright-Family)　·　[简体中文](README.zh-CN.md)

> Pick up a film where the crew left off. Find the approved version, see what can move and bring the next decision to the director.

## Try a scene

```text
$production-orchestrator Compare the approved lobby and key tag with the actual inputs for shot two. Report missing references or a model mismatch. Do not submit.
```

[Daily tools](skill/production-orchestrator/references/daily.md) Resume from existing records, trace changed references, reconcile task costs and check local rushes in batches. Check packages together, match receipt scope, compare edit usage and build a local review board. Preview a new project layout and calculate production metrics from verified records.

[Joint review](skill/production-orchestrator/references/daily.md) compares project stops, charges, reserves and pending requests with each package. Recheck the preview before use. Offline results never submit or authorize a job.

`v1.5.1` · Codex Skill · Source available

Register the director’s words once per project version. Each video draft inherits the checked camera requirements. The [package check](skill/production-orchestrator/references/preflight.md) verifies saved inputs, asset versions, compiler output and recorded settings. It cannot submit.

[Castwright](https://github.com/jamesltr0701-cell/Castwright) handles casting through final character boards. [Scoutwright](https://github.com/jamesltr0701-cell/Scoutwright) checks the location and [Propwright](https://github.com/jamesltr0701-cell/Propwright) checks objects and mechanisms. Each works independently.

The director wants the previous coat back for one close-up. The wide shot stays. Sound already has the cut. Slatewright checks which take the editor used, traces the wardrobe change to the affected shots and keeps the rest of the work moving.

## Try it

Open the film’s existing workspace in Codex. Start with a read-only check.

```text
$production-orchestrator Resume The Last Train. Which cut went to sound?
Check the coat change in scene 2. Keep the wide shot and the soundtrack.
Show me what needs a decision. Don't send messages or change files.
```

A useful answer might read “Sound received cut 3. The close-up uses coat B. The editor has the replacement, but the timeline still shows the old take. Keep the wide shot. Review the new close-up against the existing cut.”

## What should come back first?

- **Rushes only.** Get the originals by scene and see which checks were performed. Editing waits.
- **Independent first cut.** Review the assembled film at the agreed stop. A missing required reference pauses new paid submissions across the film.
- **A revision of your cut.** Keep the original timeline. Try the requested timing change on a new version and keep alternate performances separate.

Change hands at any point. Before exploring another take, reserve enough for the remaining required shots. The [handoff guide](skill/production-orchestrator/references/project-status.md) covers scope changes, reference checks and spending limits.

## Choose where to step in

| Mode | Director’s review point |
| --- | --- |
| Hands-on | Each shot or choice |
| Collaborative | A scene or batch of decisions |
| Automated | Key choices, first cut and final review |
| Delegated | A specific deliverable within agreed limits |

Mix modes by stage. You can cast the lead yourself and delegate a subtitle fix. A budget ceiling alone never authorizes spending. Existing holds stay in force.

## Follow a handoff

- [Resume a project](skill/production-orchestrator/references/project-status.md) from its existing records. Check the scope, sources and reply before continuing. A sent request can still be waiting for a response.
- [Brief a role](skill/production-orchestrator/references/startup-brief.md) with the change, what stays locked and where to stop. Open new chats only on explicit request.
- [File media](skill/production-orchestrator/references/media-management.md) locally or in the authorized LibTV library. Track what was saved, what the director chose and what made the cut separately.

The director retains creative control. Framewright can compile shots and Cutwright can review footage and select ranges. Their availability depends on the host. This Skill runs when invoked. It does not monitor a project in the background.

## Review the scene

Start with one representative unit per scene. Confirm the performance, blocking, props and camera before expanding the batch. The [read-only dashboard](skill/production-orchestrator/references/dashboard.md) shows the next decision, reference order, estimates and recorded charges. Compare local takes side by side. Leave creative decisions in the conversation.

```sh
python3 -B skill/production-orchestrator/scripts/dashboard.py snapshot.json review.html
python3 -B skill/production-orchestrator/scripts/preflight.py --strict < simulation.json
```

Historical task lookup cannot verify a pending submission. Strict replay accepts simulations only. No result authorizes spending or enforces a platform block.

## Close a film

After the director confirms formal [closeout](skill/production-orchestrator/references/closeout.md), pin the final timeline, approved deliveries and mix decisions. Reopen the archived project under a temporary name and compare all timelines, the media pool and actual playback before cleanup. A single export never starts cleanup.

The [Python workflow](skill/production-orchestrator/scripts/closeout_auto.py) keeps file inventories, subtitle checks, frame comparisons and audio measurements local. It returns a short status and saves a read-only dashboard. FFmpeg and ffprobe are required for media checks. Resolve actions and private text sync each require their own scope.

The macOS workflow previews individual candidates, checks the archive volume and file hashes again, then removes only verified local Project Manager entries and moves the dedicated desktop folder to Trash last. It never empties Trash or publishes a film. Review evidence and missing dependencies stay visible on the local dashboard.

## Install and verify

Copy the entire [skill/production-orchestrator](skill/production-orchestrator) folder into `$CODEX_HOME/skills/` (usually `~/.codex/skills/`). Keep the reference files and scripts together. If a copy already exists, compare it before replacing anything. Open a new chat and invoke `$production-orchestrator`.

The [Skill instructions](skill/production-orchestrator/SKILL.md) and reference guides are in Chinese. Offline checks use Python 3. Resolve operations need the local scripting connection and Cutwright. [Preflight](skill/production-orchestrator/references/preflight.md) compares three snapshots offline. Live submission remains separate. The [handoff checker](skill/production-orchestrator/scripts/check_resume.py) compares supplied evidence offline. The [filing tool](skill/production-orchestrator/scripts/file_media.py) previews a copy unless you specify `--apply`.

[Release manifest](release-manifest.json) lists the SHA-256 of every payload file in v1.5.1. The mirror uses fictional project examples. Keep working files and private review records in their own project.

## License

© 2026 Tairan Li · Apache License 2.0 with Commons Clause 1.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
