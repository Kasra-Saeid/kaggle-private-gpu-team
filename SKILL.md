---
name: kaggle-private-gpu-team
description: Set up or reuse personal Kaggle access across projects, run private GPU scripts with human approval, or build PyTorch notebooks with optional Google Drive checkpoints and email alerts. Use for team skill setup, Kaggle GPU and backup requests, including in Persian. Never submit automatically.
---

Respond in the user's language. Resolve paths from this SKILL.md, independent of the current project. Read [setup](references/setup.md) on first use, missing login, repair or a setup request. Guide one step at a time. Keep sign-in, consent, clipboard contents, credentials, OAuth files and Kaggle Secrets under the user's control. Never inspect them or ask for them in chat.

## Every project

Use the per-user virtual environment at ~/.kaggle-private-gpu-team/venv (Scripts/python.exe on Windows, bin/python elsewhere). TEAM below means that interpreter with -I and the absolute path to scripts/team.py. Quote paths. If installed, run TEAM check first. Reuse the reported handle, existing setup and saved Drive preference. Never force login or reconnect Drive just because the project changed. A preference is not a live Google check. Do not use another account or the system Kaggle CLI as a fallback.

## Private script

1. Prepare a single standalone UTF-8 Python file. Check for secrets, personal records, untrusted code, sensitive output, local dependencies and network requirements. Stop if unsafe. No dataset uploads, public sharing or cloud secrets in this route.
2. Run TEAM preview OWNER FILE.py. Explain file, account, new private destination, Internet off, GPU benefit, likely runtime if known, quota and output persistence. Preview IDs are illustrative.
3. Only for a requested run, execute TEAM run OWNER FILE.py on the user's interactive desktop. The user alone reviews and clicks the approval button. Never automate the dialog, bypass it, push directly or retry without fresh approval. Cancellation ends the attempt. If uncertain, check the actual printed ID before considering a retry.
4. Use TEAM status OWNER/SLUG and, on request, TEAM output OWNER/SLUG NEW_FOLDER. Verify GPU use from logs. Never infer success from submission.

## Optional PyTorch backups

Read README.md sections on Google setup and recovery, scripts/demo.py and scripts/training.py. Prepare a trusted training body in the project. Use Training, job.ping() inside long loops and job.epoch(n, higher_is_better_score, ...) after completed epochs. Restore only verified trusted files with job.restore(folder). Review config, logs, weights and sizes. Build a fresh notebook with the venv interpreter -I and absolute paths to scripts/build.py and the body followed by --project PROJECT_ROOT --experiment-name TASK-MODEL-VARIANT. Choose a meaningful English name yourself from the reviewed task, model and distinguishing settings (e.g. electricity-patchtst-h96). Use lowercase ASCII letters, digits and separating hyphens up to 72 characters. Omit private details, dates and IDs. Do not ask the user to name it or call an external AI service. Use one Training context per run. Save only reviewed extra outputs under job.artifacts before context exit. Each execution adds Tehran start time and a unique ID to one ZIP, updated in place. Rebuild legacy notebooks and explain the one-time Monitor.gs update in README.md for existing alerts. Use the actual project root (repository top level or stable workspace folder), never a temporary directory. Each root gets a stable opaque ID and a separate automatic Drive subfolder. Show the user the project folder and chosen experiment name. Never reuse a generated notebook in another project. Keep outputs outside the skill.

Explain Internet access, Drive writes, sharing, quota and optional email. Have the user attach the existing CODEX_DRIVE secret to a private notebook and start Save & Run All personally. Never use the script route for this. If sharing changed, explain who may see the data and let the user decide in the local Drive dialog. Never approve for them. Check saved_epoch >= 1 in the ZIP description and verify last.pt inside the archive before advising shutdown. Report uncertainty or failure. Never retry training automatically.
