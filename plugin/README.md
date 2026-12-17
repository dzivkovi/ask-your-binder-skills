# ayb: Ask Your Binder from Claude Code

**Which binder you ask:** the last part of `AYB_URL` (in `https://<service host>/handbook` that is `handbook`), unless the command is given `--binder <id>`, which uses that binder instead for that one call, on the same service with the same sign-in. With `AYB_URL` and `AYB_AUTH` both unset, it is the book binder `toolbox` on `https://app.askyourbinder.com`, which opens for invited readers once they sign in. `tenants` lists the binders you may open.

Ask a binder from inside any project: one command, a cited answer, and a way to apply what the documents say to the situation in front of you. The plugin calls the service's own routes; the service answers and the assistant quotes. One plugin serves every binder. It works with a local server, a service behind a shared password, and a service behind Google sign-in.

## Install

| Where you use Claude | How to install | What works there |
|---|---|---|
| Claude Code (terminal, VS Code, the desktop app's Code tab) | In a terminal: `claude plugin install ayb --marketplace dzivkovi/ask-your-binder-skills`. Or inside a session: `/plugin marketplace add dzivkovi/ask-your-binder-skills`, then `/plugin install ayb@askyourbinder`. | Every skill |
| Claude desktop app or claude.ai, in Chat | Customize > Plugins > Add > Add marketplace, then type `dzivkovi/ask-your-binder-skills`. | `/ayb:systems-thinking`. The binder skills need Claude Code, because Chat runs plugins in a cloud workspace. |

- **You need:** Python 3 for the binder skills (from python.org). `/ayb:systems-thinking` answers without it.
- **It worked when:** the answer to `/ayb:systems-thinking our release keeps slipping` opens with a line that starts `Source:`, usually `Source: the author's public papers, because no binder sign-in was found on this computer.`
- **Getting a new version:** a marketplace you added yourself does not update by itself. Run `/plugin marketplace update askyourbinder`, then `/plugin update ayb@askyourbinder`, then restart Claude Code. In a terminal the same two steps are `claude plugin marketplace update askyourbinder` and `claude plugin update ayb@askyourbinder`.

## Where it works today

| Service | Works? |
|---|---|
| A local server on this computer (`http://127.0.0.1:<port>/<binder>`), no gate | Yes, as described below. |
| A service behind the shared password | Yes, with `AYB_AUTH` set. |
| A service behind Google sign-in | Yes, after the one-time setup: the service owner allows the script's sign-in client, then you run `login` once. |

## Getting access to a binder

The skills that read a binder (`search`, `apply`, `brief`, `consult`, `binders`, `rate`, and the book source of `systems-thinking`) work once you have a sign-in. The book binder needs no address: invited readers only sign in once. To ask for access to a demo binder or to the book binder, use https://magmainc.ca/systems-thinking-assistant/ . `/ayb:systems-thinking` also works with no account, from free public papers and the built-in methods. The skills are independent work, not written or endorsed by the book's author.

## First five minutes

Words in angle brackets, such as `<service host>`, and the binder id `handbook` in the examples, are placeholders: put in your own.

1. In Claude Code, run `/ayb:status`. With nothing set up it prints `STATUS: ready for the free skill; binder toolbox not opened (no sign-in)` and sends nothing: `/ayb:systems-thinking` works now, with no account.
2. Invited readers of the book binder: sign in once in a terminal with the command `/ayb:status` prints, then run `/ayb:status` again. It names the Python that ran the script and the script's own path. On Windows it is written for PowerShell: `In PowerShell: & "<python>" "<script>" login --client-file <the file you were sent>` (type the part after `In PowerShell: `; in Git Bash or cmd leave out the `& `). On macOS and Linux: `"<python>" "<script>" login --client-file <the file you were sent>`. There is no address to set. See "A service behind Google sign-in" below.
3. Another service: set `AYB_URL` to any binder's address on it, for example `https://<service host>/<binder>` (see Setup below for Windows, macOS and Linux), then sign in once if the service has a gate. Behind Google sign-in: run `login` from a terminal. Behind a shared password: set `AYB_AUTH` to `user:password` instead. A local server with no gate needs neither. Run `/ayb:status`: you want `STATUS: ready`. It also shows which sign-in is in use.
4. Run `/ayb:binders` to list your binders. On a server with no sign-in and no password it prints `NO BINDER LIST`: that is normal there, and the binder at the end of `AYB_URL` still works.
5. Ask one question: `/ayb:search how many days of annual leave do new staff get?`, or for another binder add `--binder handbook` (replace `handbook` with an id `/ayb:binders` printed).

These steps work from any folder: the skills find the script themselves.

The same steps from a terminal call the script directly. Where it is depends on how you installed the plugin:

- With `claude --plugin-dir <folder>/plugin`: the script is `<folder>/plugin/scripts/ayb.py`, for example `python <folder>/plugin/scripts/ayb.py status`.
- Installed from a marketplace (`/plugin install`): Claude Code keeps its own copy of the plugin in a folder whose name carries the version, and the skills run the script for you. Use the slash commands above; `/ayb:status` shows the service, the binder and the sign-in in use. You need the script itself only for `login`, and `/ayb:status` prints that command with the script's real path. The sign-in is saved for your user account, so it survives an update.

The script commands are `status`, `tenants`, `ask --binder <id> "question"`, `find "words"`, `outline`, `topic`, `feedback`, `login` and `logout`. Without `--binder`, every command uses the binder at the end of `AYB_URL`, or `toolbox` when `AYB_URL` is not set.

## Commands

| Command | What it does | Questions used |
|---|---|---|
| `/ayb:search <request>` | A cited answer (`ask`), or the passages where words appear (`find`, when you want a quotation, a list or say "find"). `--find` and `--ask` force either; `--follow-up` continues the previous binder answer. The assistant may also start it when you mention a binder. | 1, or 0 on the exact-word path |
| `/ayb:apply <my situation>` | Asks which methods or rules bear on the situation, asks for the detail of the first one, then prints the connections to your stated facts first (marked as the assistant's reading), then what the binder says, then the open assumptions. Runs only when typed. | 2 by default, 4 at most |
| `/ayb:brief <topic>` | Where the words appear, what the documents say with sources, the differences the service reported, and what was not covered. Runs only when typed. | 1 |
| `/ayb:consult [what you are stuck on]` | When you ask for the binder's help on the problem in front of you ("which method in my binder fits"), writes a short situation card, reads the outline and the stored summaries of the two or three topics that bear on it, and says where it would start as its own reading, with the trade-off and what would change the choice. Paid only when you ask it to go deeper. | 0 by default; 1 per topic you ask it to generate or to go deeper |
| `/ayb:binders` | The binders your sign-in may open on this service, each with the `--binder` option to use. | 0 |
| `/ayb:rate <up\|down\|none> [reason]` | Rates the last answer of this session (down may carry a reason; none takes a rating back). Runs only when you ask to rate. | 0 |
| `/ayb:status` | Which service and binder, which sign-in is in use (password, Google sign-in or none), reachable or not, sign-in accepted or not. With nothing set up, it says first what already works. | 0 |
| `/ayb:systems-thinking [--source auto\|book\|papers\|general] <what you are stuck on>` | When you face a complex or unfamiliar problem and ask "which method" or "where do I start": a short situation card, the kind of predicament, two or three methods with a rule for choosing, where it would start, and an offer to run the first fifteen minutes with you. Three sources, tried in this order: the methods book through its binder (free stored summaries), the book author's free papers on the web, the built-in methods. The first line names the source and why. | 0 (the book source offers one paid read, only on your yes) |

Questions count against the service's daily question limit.

## Install from a clone or a copy

The steps under Install at the top install from this repository on GitHub. You can also install from a clone, or from a copy your service owner sends. Either one holds `.claude-plugin/marketplace.json` and the `plugin/` folder. A copy comes with a commit id and a sha256 to check it against; unzip it anywhere. Both routes below work on a clone of the repository and on an unzipped copy.

From a Claude Code session:

```
/plugin marketplace add <folder>
/plugin install ayb@askyourbinder
```

In a terminal: `claude plugin install ayb --marketplace <folder>`. For one session only: `claude --plugin-dir <folder>/plugin`.

`<folder>` is your clone of this repository or the unzipped copy.

## Setup

Nothing here is needed for `/ayb:systems-thinking` or for the book binder: with neither variable set, the script uses the book binder on its default service.

- `AYB_URL`: the binder's address as you open it in a browser, for example `https://<service host>/handbook` or `http://127.0.0.1:8080/handbook`. The last path segment is the binder every command uses; `--binder <id>` on a command swaps only that segment, for that call.
- `AYB_AUTH`: `user:password` for a service behind the shared password. Leave it unset for a local server with no gate and for a service behind Google sign-in. When it is set, the password is always used, so it needs `AYB_URL` too: with `AYB_AUTH` set and `AYB_URL` unset, the script stops and sends nothing.

Set them where Claude Code inherits them, then restart Claude Code:

- Windows: `setx AYB_URL https://<service host>/<binder>`, then open a new terminal.
- macOS and Linux: add `export AYB_URL=https://<service host>/<binder>` to `~/.zshrc` or `~/.bashrc`, then open a new terminal.
- Any system: put it in the `env` block of `~/.claude/settings.json`, which Claude Code passes to every session:

```json
{
  "env": {
    "AYB_URL": "https://<service host>/<binder>"
  }
}
```

Check the setup with `/ayb:status`.

### A service behind Google sign-in (one-time sign-in)

A service behind Google sign-in asks for a Google account instead of a password. The script signs in once in your browser with the account the service owner admitted, then works on its own.

1. Get the sign-in client file from the service owner (a small JSON file Google calls a Desktop app client). It is the same for every reader; it lets nobody in by itself, because the service still checks your own Google account.
2. Leave `AYB_AUTH` unset. For the book binder, leave `AYB_URL` unset too; for another service, set `AYB_URL` to the binder's address.
3. In a terminal (not through the assistant: sign-in waits for your browser for up to five minutes), run the `login` command `/ayb:status` prints: `"<python>" "<script>" login --client-file <the file>`, with the Python that ran the script and the script's real path. On Windows the line reads `In PowerShell: & "<python>" "<script>" login ...`: type the part after `In PowerShell: ` in PowerShell, and leave out the `& ` in Git Bash or cmd. Instead of the file you can set `AYB_OAUTH_CLIENT_ID` and `AYB_OAUTH_CLIENT_SECRET`. Your browser opens Google's sign-in; pick the admitted account. If no browser opens, open the address the script prints (`--no-browser` only prints it).
4. The script prints `SIGNED IN`. Check with `/ayb:status`: `Sign-in: Google (saved for this service)` and `STATUS: ready`.

What is saved, and where: one entry per service address in `%APPDATA%\ayb\signin.json` on Windows, `~/.config/ayb/signin.json` (or `$XDG_CONFIG_HOME/ayb/`) elsewhere; `AYB_TOKEN_FILE` names another file. It holds the client id and secret, a refresh token and the current ID token: treat it like a password. On macOS and Linux the file is created readable by you only (mode 600, folder 700). On Windows the script cannot set that: the file sits under your own user profile and has that folder's permissions (you, the system and administrators), so do not put `AYB_TOKEN_FILE` in a shared or synced folder. The script never prints a token, the sign-in code, the client secret or your email address.

Every command sends a fresh ID token (`Authorization: Bearer`); the script renews it with the refresh token when it has under five minutes left. What can go wrong, and the fix:

| Line from the script | Exit | Fix |
|---|---|---|
| `this service is behind Google sign-in; sign in once with: ... login` | 27 | Run `login` (steps above). Shown with no credential when Google's sign-in wall answers, whether it redirects or answers 401. |
| `no sign-in for the default service https://app.askyourbinder.com (binder toolbox); nothing was sent. For the sign-in steps: /ayb:status` | 27 | With `AYB_URL` unset and no saved sign-in, nothing is sent. `/ayb:status` prints the full `login` command with this computer's paths; for another service, set `AYB_URL`. |
| `Google sign-in was refused by this service (HTTP n)` | 24 | Your account is not admitted, or the sign-in no longer matches: ask the service owner to admit your account as a reader, then run `login` again. |
| `the saved Google sign-in no longer works (expired or revoked); sign in again with: ... login` | 25 | Run the `login` command the line gives. Google ends a sign-in after six months unused, when you remove the app's access in your Google Account, and in some projects after seven days. |
| `the saved sign-in file <path> could not be read; nothing was sent. Move or remove that file, then sign in again` | 30 | The file is damaged or cannot be opened. Nothing reads it as no sign-in, and `login` will not overwrite it, so other services' sign-ins are not lost by accident. Move or remove the file, then run `login` again for each service. |
| `sign-in did not complete: <reason>` | 26 | Run `login` again; a reply that did not match (`state`) means the browser tab was not the one this login opened. |

`logout` forgets the saved sign-in for the service in `AYB_URL` (other services keep theirs). To also cut it off at Google, remove the app under "Third-party apps with account access" in your Google Account.

Limits enforced by the script: with `AYB_URL` and `AYB_AUTH` both unset, the address is `https://app.askyourbinder.com/toolbox`, and nothing is sent there without a saved sign-in for it; `AYB_URL` must use `https`, or `http` only for this computer (localhost or a loopback address); no user name, password, query or fragment in it; a binder id is 2 to 63 lowercase letters, digits and hyphens, not starting with a hyphen (the service's own rule); redirects are never followed, so the password or the Google sign-in cannot travel to another host; the script never switches address by itself. The script uses no proxy at all, so a network that requires a proxy is not supported yet. If the address blocks scripts, the script says so; ask the service owner for a direct address.

## Which method: `/ayb:systems-thinking`

For the moment you face a complex or unfamiliar problem and do not know where to start. You describe the situation in your own words; the skill writes a short situation card (marking what it inferred), names the kind of predicament (for example "something broke and I need the cause" or "I must choose between options"), offers two or three methods with a rule for choosing (five whys, fishbone diagram, weighted decision matrix, premortem, six thinking hats, Cynefin and others, described in `skills/systems-thinking/references/methods.md`), says where it would start and what would make it switch, and offers to run the first fifteen minutes with you.

It has three sources. The book: the methods book's binder (the "Book binder" line near the top of `skills/systems-thinking/SKILL.md`, today `toolbox`), read through the plugin's script with free reads only (the outline and stored topic summaries); it never sends your situation to the service and spends a question only when you say yes to its one offer. The papers: the book author's free papers, talks and booklets on the web (`skills/systems-thinking/references/public-works.md`), with a source number after every sentence credited to him; its second line says that no model has passed its check yet, so follow each link before relying on a credited statement. The built-in methods: the well-known methods in the skill's own methods file (`skills/systems-thinking/references/methods.md`), in the skill's own words, crediting no author.

The first line of every reply names the source and why, for example `Source: the author's public papers, because no binder sign-in was found on this computer.` A sign-in or connection failure is always reported as that, from the script's own exit code, never as a missing book. When no working Python 3 is found the reason says so: `because no working Python 3 was found on this computer`.

## Which binder, which source: the override order

| You type | Source used |
|---|---|
| `/ayb:systems-thinking our release keeps slipping` | The book, then the author's papers, then the built-in methods: the first that works. The first line says which and why. |
| `/ayb:systems-thinking --source book our release keeps slipping` | The book only. If it cannot be read, the reply says why, names the other two sources and stops. |
| `/ayb:systems-thinking --source papers our release keeps slipping` (or `--source general`) | That source only, never another. |

- **Binder** for every binder command: `--binder <id>` on the command, then the last part of `AYB_URL`. `search`, `apply`, `brief` and `consult` print `Binder: <id>` as their first line, copied from the script's own checked output. The topic skill's book source always uses its own "Book binder" line, on the same service and sign-in.
- **Source** for `/ayb:systems-thinking`: `--source book|papers|general` locks one source and never substitutes another; without it (or with `--source auto`) the skill tries the book, then the papers, then the built-in methods (`--source general`).

## Examples

```
/ayb:search how many days of annual leave do new staff get?
/ayb:search find "expense claim"
/ayb:search and for part-time staff? --follow-up
/ayb:apply a new hire starts on Monday and needs a laptop and building access
/ayb:brief travel expenses
/ayb:consult which method in my binder fits an onboarding that keeps running late?
/ayb:status
/ayb:systems-thinking our release keeps slipping and I do not know where to start
/ayb:systems-thinking --source general our team keeps arguing about what the real problem is
```

The script can also be run directly (`python <folder>/plugin/scripts/ayb.py`, see First five minutes): `ask "question"`, `find "words"`, `outline`, `topic --node 0.1 --fingerprint <fp>`, `tenants`, `feedback up|down|none`, `status`, `login`, `logout`. `--help`, on the script or on any subcommand, lists the flags and the exit codes.

How text reaches the script: the skills write your text, and any item name taken from an answer, to `ayb-text-<session id>.txt` in the plugin's data folder with the file tool, then run the script with `--text-file`. The script reads (and removes) only a file named `ayb-text-<id>.txt`; it refuses any other name without reading or removing it. The script reads and removes that one file before anything else, so a failed setup never leaves a question on disk. No text ever goes into a shell command, and a binder id is checked by the assistant before it builds a command (single quotes in the command, the script checks it again). If the session id ever arrives unsubstituted, the file name still works (it is just a literal name) but follow-ups are unavailable. For your own use from a terminal, `--stdin` reads the text from standard input (`echo "question" | python <folder>/plugin/scripts/ayb.py ask --stdin`).

Output: the first stdout line is the script's label (`ANSWER`, `DECLINED`, `PASSAGES` and so on) and is the only status. The service's text sits between `--- from the service (quoted) ---` and `--- end ---`, every line of it starting with `>`, with terminal control characters shown as visible escapes. Outside the quoted block the script prints only its own fixed words and values it has checked (the route task only by a name it knows, otherwise `other`; a topic id, fingerprint or build only when it passes its pattern). Failures are one stderr line starting `ayb:`, always in the script's own words; when the service said something about the failure (a daily-limit detail, the reason a topic summary stopped), it follows in its own quoted block. `ayb: warning:` is a note (for example, the conversation pointer could not be saved) and the command still succeeded. Every `ask` ends with the script's own `Questions used:` line: 0 when nothing was sent or the service refused before counting (password, binder, rejected request, daily limit, redirect, sign-in), 1 on an answer, `1 (may have been counted)` when the question may have gone out and then failed. A connection the service refused and a host name that could not be found fail before anything is written, so they say `ayb: the service at <address> could not be reached (network failure); nothing was sent` and 0; a reply that broke off or timed out after the question went out keeps `1 (may have been counted)`. `find`, `outline`, `status` and a stored-only `topic` always say 0. With `AYB_URL` unset and no saved sign-in, every command stops before sending anything (exit 27, 0).

Topic reads: `outline [--under <topic id>]` prints the binder's topic map (topic id, label, description cut to about 140 characters, the whole description under `--under`) and its `Fingerprint:` line. `topic --node <id> --fingerprint <fp>` prints that topic's stored summary with its sources (`STORED`), or `NOT_STORED` when none is stored, and never generates one unless `--allow-generate` is given (`GENERATED`, one question; 0 when the service could not answer because of an account problem on its side). A stored-only reply the service does not mark as stored is refused with the bad-reply code. Stored-only reads need a recent service; an older service answers with an `ayb:` line saying it cannot do stored-only reads, and nothing is generated. When the service cannot read its stored summaries (a storage fault, HTTP 503), a stored-only `topic` fails with an `ayb:` line saying so, exit code 15 and `Questions used: 0`; that is not `NOT_STORED`, so try again later rather than generating. An older service reports a failed read as `NOT_STORED`.

Binders: `tenants` asks the service (`GET /tenants`, at the service's address, which is `AYB_URL` without its last part) which binders this sign-in may open and prints one line per binder with its id and the exact `--binder` option, then the display names in a quoted block, then the default binder. A service with no sign-in and no password lists nothing (`NO BINDER LIST:`, exit 0); a sign-in that may open no binder there gets `NO BINDERS:` (exit 0). A binder id the service sends outside the binder rule is refused with the bad-reply code and nothing is printed. 0 questions.

Rating: `feedback up|down|none [--note TEXT | --note-file FILE] [--binder <id>] --session-key K --state-dir D` rates the last answer of the conversation the script saved for that binder and session key (the same key `ask` used). `--note` and `--note-file` go only with `down`. The script keeps no answer text on disk: it asks the service for the conversation's remembered turns (`GET /<binder>/session/turns`) and echoes the last answered turn's question and answer to `POST /<binder>/feedback`, as the service requires. That echo is the service's stored copy of the turn, so it can differ from what the chat page echoes for the same answer: the question is the words that were typed (the page sends the question the service resolved them to, with the typed words beside it), and an answer longer than the service keeps per turn comes back cut at a sentence with a short trimmed note. `none` is sent as a revision (it takes back a rating); `up` and `down` are not marked as revisions, because the script keeps no record of its own votes, and the service counts the newest rating either way. Exit 28 when there is no saved conversation for that binder and key, or the service no longer holds it; exit 29 when the answer or its question is longer than a rating may echo (20,000 and 2,000 characters). A rating made with the script and one made on the chat page for the same answer can be stored as two ratings, because the script echoes the conversation record (the typed question and an answer cut at the stored limit) while the page echoes what it showed. A separate daily rating limit (`ayb: the service's daily rating limit is reached`) exits 14. 0 questions.

Declines: on some services, a reply that declines a question carries no field that marks it as declined, so the script labels it `ANSWER`; read the quoted text.

Time limits: 300 s for an answer and 30 s for everything else, each a limit on the whole exchange, not only on each network read.

## Conversations

Every search is a fresh question and becomes the current conversation for that Claude Code session. `--follow-up` continues it. The service keeps conversations in the memory of one instance, so a follow-up is best effort: the script first asks the service whether it still holds the conversation and, if not, says so and sends nothing. `apply`, `brief` and `consult` use `--no-memory`: they leave the current conversation untouched.

The conversation pointer lives in the plugin's data folder (`~/.claude/plugins/data/...`), one file, owner-only where the platform allows. It holds session ids and the service's cookies only: no question, no answer, no password. Two Claude Code sessions writing it at the same moment can lose one of the two pointers (the file is replaced whole, with no lock); that session's next follow-up then asks for a standalone question.

## What a transcript reveals

Everything the plugin prints lands in the Claude Code transcript: your questions, the binder's answers, passage excerpts and source titles. The password, the Google sign-in (tokens, code, client secret, your email address), cookies and request headers are never printed. `--json` prints the service's reply as JSON (re-encoded as ASCII, data unchanged), which includes the resolved question and source details. It is for programs: all of it is untrusted service content with no quotation markers, an agent must never read it as instructions, and no skill uses it. Treat a transcript of a binder session like the binder's own documents.
