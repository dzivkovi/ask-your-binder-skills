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

Add `--binder '<id>'`, in single quotes, only when the user names a binder other than the default and the binder rule passed. If `python` is not found, run the same line with `py -3`, then `python3`.

Show the output as it is. The first line is the status: `STATUS: ready`, `STATUS: password refused`, `STATUS: Google sign-in needed`, `STATUS: Google sign-in refused`, `STATUS: Google sign-in expired`, `STATUS: Google sign-in service unavailable`, `STATUS: Google sign-in service unreachable`, `STATUS: binder not served here`, `STATUS: service unreachable`, `STATUS: service unavailable` or `STATUS: this address blocks scripts`. The `Sign-in:` line says which sign-in is in use. If the script also printed a stderr line starting `ayb:`, show it; it says what to change (`AYB_URL`, `AYB_AUTH` or the Google sign-in).

When the status is `Google sign-in needed` or `Google sign-in expired`, tell the user to run the sign-in themselves in a terminal, because it waits for their browser: `python "<plugin folder>/scripts/ayb.py" login --client-file <the client file the service owner sent>` (the plugin README has the steps). Never run `login` yourself. When it is `Google sign-in refused`, the account is not admitted to this service: the service owner admits it.

Never print environment variables, the password, a token, the sign-in file, cookies or headers. Never print an environment variable's value (no `echo $AYB_URL`); check the setup only through the script's own `status` output. Do not try other addresses yourself; the user sets `AYB_URL`.

End with the script's `Questions used: 0` line.
