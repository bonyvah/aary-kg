# Driving the agent factory

The factory is a GitHub Actions setup that lets an agent work on issues without
anyone watching. Three workflows run it: `agent.yml` (the worker),
`agent-review.yml` (the reviewer) and `agent-merged.yml` (closes the issue). This page tells you how to steer it.

## The short version

1. Write an issue from the Task or Bug template.
2. Add the label `agent:ready`.
3. The agent works on a branch linked to the issue (it shows under the issue's
   Development section), then opens a pull request into `dev`.
4. A reviewer checks the PR and sends findings back to the agent.
5. You read the PR and merge it. Merging into `dev` closes the issue. The agent
   never touches `main`.

## Labels

The workflows set most labels for you. You only add `agent:ready` yourself.

| Label | Meaning |
| --- | --- |
| `agent:ready` | You add it to start the agent on an issue. It is removed when a run starts. |
| `agent:running` | A run is in progress. Wait for it to end. |
| `agent:blocked` | The agent stopped and asked questions. They are in a comment on the issue. Answer with `/agent <answers>`. |
| `agent:pr-open` | The agent finished and opened (or updated) a pull request into `dev`. |
| `agent:failed` | The run crashed or ended without a result. The comment links to the logs. Label `agent:ready` again or comment `/agent <hint>` to retry. |
| `agent:needs-human` | The agent made no new commits, touched protected files, or the reviewer still asked for changes after the last round. A person must look. |

## The `/agent` command

Comment `/agent <text>` to talk to the agent. The comment must start with `/agent`.

- **On an issue:** use it to answer the agent's questions (`agent:blocked`), or to
  give a hint before a retry.
- **On a pull request:** the agent reads your text as review feedback, fixes the
  PR and pushes to the same branch.

Only people with write access to the repository can use it. Comments and labels
from anyone else are ignored.

## Reviewer

When the agent opens or updates a PR, the reviewer reads it and posts its
findings. If it asks for changes, it sends them to the agent, which fixes the PR.
This repeats up to `FACTORY_REVIEW_ROUNDS` times. After that the PR gets
`agent:needs-human` and the next move is yours.

## Repo variables

Set these under Settings > Secrets and variables > Actions > Variables.

| Variable | Default | What it does |
| --- | --- | --- |
| `FACTORY_ENABLED` | none (off) | Kill switch. Nothing runs unless it is exactly `true`. |
| `FACTORY_MODEL` | none, you must set it | The model the agent uses. |
| `FACTORY_DAILY_RUNS` | `20` | Most agent and review runs in 24 hours, across all issues. |
| `FACTORY_REVIEW_ROUNDS` | `3` | Most review rounds on one PR. |
| `FACTORY_REVIEW_MODEL` | the value of `FACTORY_MODEL` | The model the reviewer uses. |

`FACTORY_APP_ID` and the secret `FACTORY_APP_KEY` belong to the GitHub App the
factory uses to push and comment. They are setup, not tuning.

## Good to know

- The acceptance checks in the issue are the spec. Keep them concrete.
- Boxes ticked under "Needs the owner" make the agent stop and ask.
- The agent may not change `.github/`, `.claude/`, `AGENTS.md`, committed
  screenshots or the `Makefile` check targets. If the task needs that, it stops.

## Turning it off

Set `FACTORY_ENABLED` to anything but `true` (or delete it). Nothing new
starts. Set it back to `true` to resume.
