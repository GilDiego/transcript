# 4. Share the CLI with `uvx` from a public repo; the README points to the skill

Date: 2026-12-21

## Status

Accepted (not built yet)

## Context

The user wants to give `/transcript` to his cousin Mau as hands-off as possible. A skill is only instructions: the agent reads it and runs the `transcript` CLI, which must run on Mau's machine. The repo is private, so today Mau cannot even clone it, and the README asks for a clone, a venv and a PATH change.

## Decision

The user chose:

1. Make this repo public.
2. Run the CLI with `uvx --from git+https://github.com/GilDiego/transcript transcript "<URL>"`: `uv` downloads the program into its cache and runs it, with no clone, venv or PATH. Mau only installs `uv` once.
3. The skill lives in this repo (`skill/transcript/SKILL.md`) and the README points to it; an agent given the repo link reads the README, finds the skill and runs the command. Installing the skill is optional, for a permanent `/transcript`.
4. The user's own PC rules (`--whisper` always, his output folder) stay in the private skills repo.

Whisper stays out of the plain install ([0003](0003-whisper-optional-extra.md)).

## Alternatives considered

- **Plain fetch of YouTube captions from the skill, no program** · dropped: YouTube needs signed requests and blocks bots; that is why the CLI uses yt-dlp.
- **Pull the transcript from the YouTube page in a browser** · dropped: breaks when YouTube changes its page and pushes the whole text through the agent (thousands of tokens), where the CLI costs zero.
- **A hosted API the skill calls with `curl`** · dropped: a server to maintain, and YouTube often blocks cloud IPs.
- **Clone + venv + PATH install** · dropped: too many manual steps for Mau.

## Consequences

- Open work: make the repo public, rewrite `skill/transcript/SKILL.md` to be user-agnostic with the `uvx` command, and point the README to it.
- skills-public can drop its own `transcript` copy or keep a link to this repo, so there is a single source.

Source: Claude Code thread «PRs pendientes» in the Obsidian folder, 2026-12-20/21.
