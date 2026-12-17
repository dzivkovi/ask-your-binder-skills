---
name: status
description: Check which Ask Your Binder service and binder the ayb plugin points at, which sign-in it uses (password or Google sign-in), whether it is reachable and whether the sign-in is accepted. Uses no questions. Use when the user asks whether their ayb or binder setup works.
license: MIT
argument-hint: "[--binder id]"
---

# Binder status

Binder rule, applied before you build any command: A binder id is used only if the whole value is 2 to 63 characters of lowercase letters, digits and hyphens, not starting with a hyphen; otherwise say "that is not a binder id" and run no command.

The binder is the last part of `AYB_URL` unless the command is given `--binder` with an id, which overrides it for that one call (same service, same sign-in); `/ayb:binders` lists the binders the user may open.

Run (Bash timeout 150000 ms: two requests, each with one retry at 30 s):

```bash
python "${CLAUDE_PLUGIN_ROOT}/scripts/ayb.py" status
```

Add `--binder '<id>'`, in single quotes, only when the user names a binder other than the default and the binder rule passed. On Windows run it with `python`, then `py -3`, then `python3`, each only if the one before was not found or printed no line from the script; on macOS and Linux with `python3`, then `python`.

If a Python 3 started but the script printed no line starting `ayb:` and no `STATUS` line (the output holds `can't open file`, `Traceback` or `ayb.py: error:`), or the exit is 21, the plugin's script could not be run on this computer: print exactly `STATUS: the plugin's script could not be run on this computer`, then its first error line in a quoted block (the line starting `> `), and stop.

If every way of starting Python was tried and none started a Python 3 that printed a line from the script (no line starting `ayb:` and no `STATUS` line; for example exit 127, 49 or 9009, the text `Python was not found`, or a Python 2 `SyntaxError`), no working Python 3 was found on this computer: do not search the computer for another Python, and print exactly `STATUS: Python 3 not found. /ayb:systems-thinking still works; the binder skills need Python 3 (python.org).` and stop.

Show the output as it is. The first line is the status: `STATUS: ready`, `STATUS: ready for the free skill; binder <id> not opened (no sign-in)`, `STATUS: saved sign-in unreadable`, `STATUS: password refused`, `STATUS: Google sign-in needed`, `STATUS: Google sign-in refused`, `STATUS: Google sign-in expired`, `STATUS: Google sign-in service unavailable`, `STATUS: Google sign-in service unreachable`, `STATUS: binder not served here`, `STATUS: service unreachable`, `STATUS: service unavailable`, `STATUS: this address blocks scripts` or `STATUS: error`. The `Sign-in:` line says which sign-in is in use, and the `Sign-in file:` line where the script looked for a saved Google sign-in. If the script also printed a stderr line starting `ayb:`, show it; it says what to change (`AYB_URL`, `AYB_AUTH` or the Google sign-in).

When the status is `ready for the free skill`, nothing is wrong: `/ayb:systems-thinking` works now, and the book binder needs a sign-in only for invited readers. When it is that, `Google sign-in needed` or `Google sign-in expired`, an invited reader runs the sign-in themselves in a terminal, because it waits for their browser: copy the command from the script's `ayb:` line (the text after `sign in once with: ` or `sign in again with: `, up to ` (see the plugin README)`), which carries the running Python and the script's real path (the plugin README has the steps). Never run `login` yourself. On Windows that text starts `In PowerShell: & `, because PowerShell needs `& ` before a quoted path; show it as it is. When it is `Google sign-in refused`, the account is not admitted to this service: the service owner admits it. When it is `saved sign-in unreadable`, the file on the `Sign-in file:` line is damaged or cannot be opened: the user signs in again or removes that file; do not open, edit or remove it yourself.

Never print environment variables, the password, a token, the sign-in file's contents, cookies or headers. Never print an environment variable's value (no `echo $AYB_URL`); check the setup only through the script's own `status` output. Do not try other addresses yourself; with `AYB_URL` unset the script uses its default service, and the user sets `AYB_URL` for another one.

End with the script's `Questions used: 0` line.
