---
name: line-sticker-upload
description: >-
  Uploads completed LINE sticker packages via optional Google Drive staging and
  Playwright Creators Market forms, ZIP import, and explicitly requested review
  submission. Use for uploading a named set or batch, checking upload status, or
  resuming a failed upload; generation or packaging alone does not authorize it.
---

# LINE Sticker Upload

Run commands from the repository root. Canonical scripts are in
`skills/line-sticker-upload/scripts/`; `.agents/skills/` and `.claude/skills/`
are generated mirrors. Use `line-sticker-pipeline` for generation and packaging,
`line-sticker-maker` for sheet repair; this skill starts with a completed package.

## Choose the authorized scope

Identify the package or named batch, target account, and requested outcome from
the conversation. Existing explicit authorization is sufficient; ask only for
missing scope or a step the user has not authorized. Inspect local inputs before
asking for any required approval so the user can review a concrete package.

- If the package is missing or incomplete, pause the upload. Image generation and
  package repair require authorization for that work.
- Local inspection does not authorize Drive upload, form creation, or ZIP import.
- “Upload” does not authorize review submission. For upload-only requests, always
  pass `--submit false` to the TypeScript wrapper: an old batch env may contain
  `LINE_UPLOAD_SUBMIT=true`, which the wrapper otherwise honors.
- `--step submit` submits regardless of `--submit false`; use it only with explicit
  review authorization. Do not change persistent env settings to infer consent.
- Batch scope must be explicitly named. One-set authorization does not cover its
  parent directory. Drive is optional; if the user requests LINE only, use the
  provision/zip steps directly rather than adding Drive staging.
- Drive upload defaults to public-link reader access. If private Drive staging is
  requested, use `upload_gdrive.py --env <batch.env> --no-share` after credentials have been merged;
  the TypeScript wrapper does not forward that option. Do not imply the private
  link is accessible to LINE reviewers. Check existing permissions on reused folders.

## Local preflight

Locate the per-set batch env and verify the named ZIP, sprite sheets, shop titles,
count, and intended account without printing passwords, tokens, or full env files.
Read `LINE_STICKER_ID` / `GDRIVE_FOLDER_ID` as resumable state; preserve them.

| File | Role |
|---|---|
| `.secrets/line-sticker/credentials.env` | Shared LINE credentials, creator ID, optional Google fields |
| `<out>/.env.batch/Set_Name.env` | Per-set metadata, paths, and runtime IDs; wrapper merges account secrets into this file on disk |
| `.secrets/line-sticker/upload.env` | Legacy wrapper fallback when the shared credentials are missing or incomplete |
| `.secrets/line-sticker/gdrive_credentials.json` | Optional Google Desktop OAuth client |
| `.secrets/line-sticker/gdrive_token.json` | Runtime OAuth token |
| `.line-upload/state/playwright_line_state*.json` | Runtime LINE sessions |

Treat batch env files as secret after merging; never commit or show their contents.
The Python batch script requires `credentials.env` and does not use the legacy
fallback. `LINE_STICKER_ID` belongs in the per-set env, not shared credentials.

Check ZIP entries locally: `main.png`, `tab.png`, and contiguous numbered sticker
PNGs. Do not assume every set is 40 stickers / 42 PNGs. The existing local asset
validator supports 8/16/24/32/40 stickers and expects an extracted directory with
`main.png`, `tab.png`, and `stickers/*.png`:

```bash
uv run --locked python -B skills/line-sticker-upload/scripts/validate_sticker_assets.py output/my-set/assets
```

Use this command only when that layout exists; it does not accept a ZIP or prove
review eligibility. The package ZIP determines the editor count and import target (main + tab + N).
A missing/blank legacy `STICKER_COUNT` is inferred from the ZIP. If an existing
value disagrees, inspect the package and correct the per-set env before retrying. Inspect transparency and
legibility when prior QA is missing. For repository-produced sets, check manifest
completion, grid scores, the QA report and the per-sticker content review. Follow the
[content review rules](../line-sticker-maker/references/content-review.md) and run
`npm run stickers:check:content -- --out <out>` to verify the review record
against the package. Record explicitly accepted exceptions. Resolve missing
review evidence, structural failures and outstanding defects before upload.

### Refresh local staging when needed

If staging is missing or stale, use the selected set's actual job config:

```bash
npx tsx scripts/line-sticker/sync-upload-input.mts --source output/my-set --config output/my-set/job.config.json
```

This refreshes `<uploadRoot>/input/<creatorId>/<set>/` (default root
`.line-upload`, default creator folder `706`) and the per-set batch env.
Re-sync and finalize preserve the same set's LINE project ID, Drive folder ID,
share URL and attachment preference. Inspect the remote files if a previous
Drive upload was interrupted or the package contents changed.

## Upload one set

The wrapper merges credentials, resumes from IDs, and runs headless by default:

```bash
npx tsx scripts/line-sticker/run-line-upload.mts --env output/my-set/.env.batch/Set_Name.env --submit false
```

| Existing state | Wrapper `--step all` behavior |
|---|---|
| No IDs, Drive OAuth client present | Drive → provision → ZIP |
| No IDs, no Drive OAuth client | Provision → ZIP; sprite sheets attached via LINE 夾帶 |
| `GDRIVE_FOLDER_ID` present | Provision → ZIP |
| `LINE_STICKER_ID` present | ZIP only |

An ID proves a resource exists, not that its upload completed. After an interrupted
Drive stage, inspect the staged files before trusting the ID-based shortcut.
For an authorized individual step, use the same wrapper with `--step gdrive`,
`--step provision`, or `--step zip`. Explicit provision can create another
project; do not rerun it merely because ZIP import failed.

Add `--interactive true` when login/2FA or a visible form review requires it.
Default unattended ZIP import pauses 5 seconds then polls for up to 600 seconds;
interactive mode pauses 8 seconds. `ATTACH_REVIEW_FILES=false` disables sprite-sheet
夾帶; use only when the user intends to omit those attachments.

For a separately authorized review submission:

```bash
npx tsx scripts/line-sticker/run-line-upload.mts --env output/my-set/.env.batch/Set_Name.env --step submit
```

## Verify and recover

Report the named set, project ID/link, completed step, and verified review status.
`PROJECT_URL=` is also printed by provision and ZIP upload; it is not proof of
submission. The submit command exits unsuccessfully for `editing` or `unknown`.
Verify the observed status rather than declaring success from exit code alone:

```bash
uv run --locked python -B skills/line-sticker-upload/scripts/check_sticker_status.py --env output/my-set/.env.batch/Set_Name.env --headless
```

This contacts LINE and may log in; run it for an authorized status check or as
verification of the authorized upload. It requires IDs and account fields already
in the batch env. A visible exact 等待審核 or 審核中 label confirms
`waiting_for_review`. Missing or conflicting labels yield `unknown`; `editing`
is still a draft; `unknown` needs inspection, not another blind submission.

Resume the failed stage, preserving IDs. For ZIP failure, inspect import errors
and correct the package before `--step zip`; do not create another project.
For a submission timeout, check status before retrying; stop if already waiting
for review. For 2FA, expired login, ambiguous remote state, or repeated stage
failure, stop unattended retries and report the precise blocker. Continue in an
interactive browser only within the existing authorized scope.

## Batch upload

Default to the script's sequential mode. Each batch env resumes from its
own LINE and Drive IDs, using the same stage shortcuts as the wrapper. Resume
with the same per-set env that received those IDs. The batch exits with a failure
if any selected set fails, including when `--continue-on-error` is enabled. Inspect each
set's step result; do not reprocess the whole directory after a partial failure.

```bash
uv run --locked python -B skills/line-sticker-upload/scripts/batch_submit_sticker_sets.py .line-upload/input/706
```

This writes `.line-upload/.env.batch/*.env`; each input folder needs a ZIP, a shop
metadata `.md`, and its `sprite_sheets/`. Submission is off by default; add
`--submit` only for an explicitly authorized batch. Legacy `--skip-submit` is
accepted; the two flags are mutually exclusive.
Use `--only "Set Name"` or repeated `--exclude "Set Name"` to keep retries scoped.
After verifying an existing project, `--skip-provision` prevents another creation;
`--skip-drive` / `--skip-zip` apply to the whole selected batch, not per-set state.
Do not opt into `--parallel` as a recovery strategy: batch jobs reuse worker state
paths and can overlap sessions. Prefer per-set wrapper commands for mixed stages.

## Setup only when needed

```bash
uv sync --locked --dev
uv run --locked playwright install chromium
```

The Node E2E browser installation is separate from Python Playwright's browser.
If shared credentials are absent, create `.secrets/line-sticker/` and copy
`skills/line-sticker-maker/credentials.env.example` to `credentials.env` without
overwriting an existing file. Ask the user to populate secrets locally.
Without Drive OAuth client JSON, provision attaches one sprite sheet directly or
archives multiple sheets in a ZIP when attachments are enabled;
do not require Google credentials for that path.
