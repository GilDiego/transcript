# 4. Share the CLI with `uvx` from a public repo; the README points to the skill

Date: 2026-12-21

## Status

Accepted (not built yet)

## Context

`/transcript` should be easy to share with people who do not program. A skill is only instructions: the agent reads it and runs the `transcript` CLI, which must run on their machine. While the repo is private they cannot even clone it, and the README asks for a clone, a venv and a PATH change.

## Decision

1. Make this repo public.
2. Run the CLI with `uvx --from git+https://github.com/GilDiego/transcript transcript "<URL>"`: `uv` downloads the program into its cache and runs it, with no clone, venv or PATH. People only install `uv` once.
3. The skill lives in this repo (`skill/transcript/SKILL.md`) and the README points to it; an agent given the repo link reads the README, finds the skill and runs the command. Installing the skill is optional, for a permanent `/transcript`.
4. The public skill has no personal settings, such as always passing `--whisper` or an output folder.

Whisper stays out of the plain install ([0003](0003-whisper-optional-extra.md)).

## Alternatives considered

- **Plain fetch of YouTube captions from the skill, no program** · dropped: YouTube needs signed requests and blocks bots; that is why the CLI uses yt-dlp.
- **Pull the transcript from the YouTube page in a browser** · dropped: breaks when YouTube changes its page and pushes the whole text through the agent (thousands of tokens), where the CLI costs zero.
- **A hosted API the skill calls with `curl`** · dropped: a server to maintain, and YouTube often blocks cloud IPs.
- **Clone + venv + PATH install** · dropped: too many manual steps.

## Consequences

- Open work: make the repo public, rewrite `skill/transcript/SKILL.md` to be user-agnostic with the `uvx` command, and point the README to it.
- Any other copy of the skill should link to this repo, so there is a single source.
