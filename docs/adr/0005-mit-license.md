# 5. MIT license for the public repo

Date: 2026-12-21

## Status

Accepted

## Context

The repo became public so others (the user's cousin Mau first) can run it with `uvx` ([0004](0004-share-with-uvx-from-a-public-repo.md)). A public repo without a license is legally view-only: nobody may use or copy the code.

## Decision

The user chose the MIT license («sí me gustaría lo de la MIT, definitivo»): `LICENSE` at the root and `license` in `pyproject.toml` (PR #5). The repo was made public after PR #6 brought it to `main`.

## Alternatives considered

- **No license** · public but nobody may legally use it.

## Consequences

Anyone may use, change or sell the code if they keep the copyright notice; no warranty. Public repos of the user default to MIT unless an ADR says otherwise.

Source: Claude Code thread «pendientes» in the Obsidian folder, 2026-12-21.
