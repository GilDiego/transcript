# 9. Raw text without a language model

Date: 2026-12-12

## Status

Accepted

## Context

Agents run this program. If an agent reads or writes a complete transcript, it uses thousands of tokens, and the model
can change the words. Punctuation, summaries and topics are useful for some users, but they need a model.

## Decision

- The program writes the text of the captions or of Whisper. It joins the texts, decodes HTML entities,
  removes extra spaces, escapes Markdown characters and divides the text into paragraphs with fixed rules. It does not
  change the words.
- The main path calls no language model.
- `src/transcript/postprocess.py` is the only place for a later operation with a model. An operation receives a document
  and returns another one. The hidden option `--post` selects it. No operation exists.
- The standard output contains only paths, and the skill tells the agent not to read the file.

## Consequences

- A transcript costs no tokens.
- The same captions always give the same text.
- The errors of the captions stay in the file.
- A later operation requires no change in the rest of the program.
