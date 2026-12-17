# Ask Your Binder: Claude Code skills for systems thinking and problem solving

Agent skills for Claude Code. Describe a hard problem in your own words: the `/ayb:systems-thinking` skill names the kind of problem, offers two or three fitting methods with a rule for choosing between them, and says where it would start. When you want it, the same plugin also gives cited answers from a book or from your own documents through Ask Your Binder.

It is for people who use Claude Code and are stuck on a complex problem: a cause nobody has found, a choice between options, a plan that might fail. It works as soon as it is installed, with no account and no payment, and it is MIT licensed.

## Install

| Where you use Claude | How to install | What works there |
|---|---|---|
| Claude Code (terminal, VS Code, the desktop app's Code tab) | In a terminal, one line: `claude plugin install ayb --marketplace dzivkovi/ask-your-binder-skills` | Every skill |
| Claude desktop app or claude.ai, in Chat | Customize > Plugins > Add > Add marketplace, then type `dzivkovi/ask-your-binder-skills` | `/ayb:systems-thinking`. The binder skills need Claude Code, because Chat runs plugins in a cloud workspace. |

Inside a Claude Code session, the same install is two lines:

```
/plugin marketplace add dzivkovi/ask-your-binder-skills
/plugin install ayb@askyourbinder
```

- **You need:** nothing for `/ayb:systems-thinking`. The binder skills need Python 3 (from python.org).
- **Getting a new version:** In Claude Code: a marketplace you added yourself does not update by itself. Run `/plugin marketplace update askyourbinder`, then `/plugin update ayb@askyourbinder`, then restart Claude Code. In the desktop app, see below.
- **Setting an address on macOS or Linux** (only for a binder other than the book): `export AYB_URL=https://<service host>/<binder>` in `~/.zshrc` or `~/.bashrc`. On any system, the `env` block of `~/.claude/settings.json` works too; see [plugin/README.md](plugin/README.md).

Then describe what you are stuck on:

```
/ayb:systems-thinking our release keeps slipping and I do not know where to start
```

It worked when the answer opens with a line that starts `Source:`, then gives where to start and three to five steps that use your own facts. Usually the first lines are these two:

```text
Source: the author's public papers, because no binder sign-in was found on this computer.
Not checked on this model: follow each link before relying on a statement credited to the author.
```

### In the Claude desktop app

The desktop app has two places that use plugins, and each has its own install.

| | Chat | Code tab |
|---|---|---|
| Add it | Customize > Plugins > Add > Add marketplace, type `dzivkovi/ask-your-binder-skills`, then add `ayb` | Already there if you installed it in Claude Code on this computer. If not: **+** next to the prompt box > Add plugins |
| Get new versions | Open the marketplace's menu and turn on **Sync automatically** once. Or choose **Check for updates** when you want them | The same as Claude Code (above) |
| What works | `/ayb:systems-thinking` | Every skill |
| Where it lives | Your Claude account, so it is also on claude.ai | This computer |

If you uploaded a plugin file before, remove it first (the plugin's menu > Remove). An uploaded file has no link to this repository, so it never gets new versions.

## What this repository shows

It is a public, working example of asking private documents questions from inside an AI agent: the same documents invited readers can ask in a browser. The skills follow the open Agent Skills format, and their script calls the Ask Your Binder service through its HTTP API. An MCP connector is not available yet.

## Problem solving methods it can offer

From the built-in methods (`--source general`), the skill sorts your situation into one of eight kinds of problem and offers two or three of its methods. Each method, with when to use it, when to skip it and its first three steps, is described in `plugin/skills/systems-thinking/references/methods.md`.

| Your situation | Methods |
|---|---|
| I do not understand what is going on | Five Ws and H, concept map, stakeholder map |
| Something broke and I need the cause (root cause analysis) | Five whys, fishbone diagram, "what changed" timeline, is / is-not comparison |
| I must choose between options | Weighted decision matrix, one-way or two-way door with cost of delay |
| It might go wrong | Premortem, simple risk list |
| It is too big to start | Break it down with must / should / could, find the bottleneck first |
| People see it differently | Six thinking hats, walking each stakeholder's viewpoint |
| I am not sure it is the right problem | Restate the problem five ways, why / how laddering |
| Many parts affect each other | Cynefin as a first sort, causal loop sketch |

## Three sources, and the first line says which

With no account, the skill answers from the author's free published papers: one or two sentences on where to start, three to five steps that use your own facts, and the sources with their links. Its first line says so, for example `Source: the author's public papers, because no binder sign-in was found on this computer.`, and its second line is the label `Not checked on this model: follow each link before relying on a statement credited to the author.` When no paper can be opened, or none covers the question, it answers from the built-in methods and says so.

With `--source general`, it writes a short card of your situation, names the kind of problem, offers two or three methods with a rule for choosing between them, says where it would start, and offers to run the first fifteen minutes with you; from the book, it does the same with two or three of the book's stored topic summaries, with their sources, in place of the methods.

The book is a licensed methods book on systems thinking, kept in a private binder for invited readers. The author's free papers, which the papers source reads first (it may also search the web for more of his published work), are listed in `plugin/skills/systems-thinking/references/public-works.md`.

| You type | Source used |
|---|---|
| `/ayb:systems-thinking our release keeps slipping` | The book, then the author's papers, then the built-in methods: the first that works. The first line says which and why. |
| `/ayb:systems-thinking --source book our release keeps slipping` | The book only. If it cannot be read, the reply says why, names the other two sources and stops. |
| `/ayb:systems-thinking --source papers our release keeps slipping` (or `--source general`) | That source only, never another. |

## With the book binder, nothing is spent until you say yes

With access to the book binder, the book source spends nothing until you agree.

| Step | What happens | Questions used |
|---|---|---|
| 1 | The skill reads the book's outline. Your situation is never sent to the service. | 0 |
| 2 | It reads two or three stored topic summaries and answers. First line: `Source: the book (binder toolbox, stored summaries, questions used: 0).` | 0 |
| 3 | When a topic has no stored summary, it asks: "Say yes and I will read <its label>; that uses 1 question of today's limit." | 0 |
| 4 | Only on your yes, one question. First line: `Source: the book (binder toolbox, a summary written on your yes, questions used: 1).` | 1 |
| 5 | To go further: "To apply the book to your facts, type `/ayb:apply --binder '<id>' <your situation>`; it uses 2 questions of today's limit." | 2 |

The public-papers source is labelled "not checked on this model": follow each link before relying on a statement credited to the author.

## When you want answers from your own documents

Everything above works without a binder. The skills below answer from one: your own documents, set up for you as a binder in Ask Your Binder, such as a company's brand guidelines or a policy manual, and every answer cites its sources. That is the full version of the product. The book is one binder among several.

| Skill | What it does | Questions used |
|---|---|---|
| `/ayb:search` | A cited answer, or the passages where words appear | 1, or 0 on the exact-word path |
| `/ayb:apply` | Which methods or rules in the binder bear on your situation, then what the binder says | 2 by default, 4 at most |
| `/ayb:brief` | What the documents say on a topic, with sources, and what was not covered | 1 |
| `/ayb:consult` | The two or three topics in the binder that bear on your problem, from stored summaries | 0 by default |
| `/ayb:binders`, `/ayb:status`, `/ayb:rate` | Your binders, your setup, a rating of the last answer | 0 |

They work once you have a sign-in. The book binder needs no address: an invited reader signs in once, with the command `/ayb:status` prints. Questions count against the service's daily question limit. `--binder <id>` chooses the binder for the other skills (`/ayb:search`, `/ayb:apply`, `/ayb:brief`, `/ayb:consult`); without it they use the last part of `AYB_URL`. `/ayb:systems-thinking` always reads its own book binder.

To have your own documents set up as a binder, start here: https://magmainc.ca/ask-your-binder

The book binder is open to invited readers, who sign in with their Google account. To ask for access to a demo binder or to the book binder, use https://magmainc.ca/systems-thinking-assistant/ . No terminal? Invited readers can also ask the book in a browser.

The full guide, with every command, the setup and the sign-in steps: [plugin/README.md](plugin/README.md).

## Other agents

The skills follow the open Agent Skills format. Tested so far: Codex CLI 0.160.0 finds the topic skill when the folder `plugin/skills/systems-thinking` is copied into `.agents/skills/` in a project, and `$systems-thinking --source general <your situation>` answers with the same first line. The papers and book sources, and the other skills, are not tested outside Claude Code; the book source and the other skills rely on Claude Code's variables to find the script.

## The book and its author

The book binder holds *Systems Thinker's Toolbox: Tools for Managing Complexity* by Dr. Joseph Kasser (CRC Press), and the skill's papers source reads his free papers. Neither the binder nor the systems thinking skill would exist without his work. The skills are independent work, not written or endorsed by the book's author.

- The book, at its publisher: [routledge.com](https://www.routledge.com/Systems-Thinkers-Toolbox-Tools-for-Managing-Complexity/Kasser/p/book/9780367780883)
- His website: [therightrequirement.com](https://therightrequirement.com/)

## Licence

MIT, see [LICENSE](LICENSE).
