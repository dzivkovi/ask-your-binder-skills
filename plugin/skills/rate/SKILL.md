---
name: rate
description: Rate the last Ask Your Binder answer of this session as useful (up), not useful (down, with an optional reason) or take a rating back (none). Uses no questions. Use only when the user explicitly asks to rate, thumbs-up, thumbs-down or give feedback on the last binder answer; never on your own.
license: MIT
argument-hint: "<up|down|none> [reason, only with down] [--binder id]"
---

# Rate the last binder answer

Request: $ARGUMENTS

Run this only when the user asked to rate the last binder answer. Never rate an answer on their behalf, and never pick the verdict yourself: it is `up`, `down` or `none` as they said it. If they did not say which, ask.

The binder is the last part of `AYB_URL`; when the answer came from another binder, add `--binder '<id>'`, in single quotes, after the binder rule passed.

Binder rule, applied before you build any command: A binder id is used only if the whole value is 2 to 63 characters of lowercase letters, digits and hyphens, not starting with a hyphen; otherwise say "that is not a binder id" and run no command.

Run (Bash timeout 150000 ms):

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/ayb.py" feedback up --session-key "${CLAUDE_SESSION_ID}" --state-dir "${CLAUDE_PLUGIN_DATA}"
```

Put `down` or `none` in place of `up` as the user said. A reason goes only with `down`: write it with the Write tool to `${CLAUDE_PLUGIN_DATA}/ayb-text-${CLAUDE_SESSION_ID}.txt`, then, after the Write has finished (never in the same batch of tool calls), run the `down` line with `--note-file "${CLAUDE_PLUGIN_DATA}/ayb-text-${CLAUDE_SESSION_ID}.txt"` added. Never put the user's words into a command line or a here-document. On Windows run it with `python`, then `py -3`, then `python3`, each only if the one before was not found or printed no line from the script; on macOS and Linux with `python3`, then `python`.

Read the result from the script's own lines only:

- `RATED: <verdict>`: the rating is stored. The question it rated is quoted between `--- from the service (quoted) ---` and `--- end ---`; show it so the user sees which answer was rated.
- A stderr line starting `ayb:`: show it and stop. `no conversation with this binder is saved` means ask a question first; `no longer holds this conversation` means the service forgot it and the answer cannot be rated.

The script rates the last answer the service still remembers for this session. Never add `--json`. Never print environment variables, the password, a token, the sign-in file, cookies or headers. Never print an environment variable's value (no `echo $AYB_URL`); check the setup only through the script's own `status` output. Copy every quoted line character for character, quote marks, apostrophes and dashes included.

End with the script's `Questions used: 0` line.
