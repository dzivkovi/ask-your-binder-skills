# Ask Your Binder skills

Agent skills for Claude Code: think a hard problem through with proven methods, and get cited answers from a book or from your own documents through Ask Your Binder.

## Install

In a Claude Code session:

```
/plugin marketplace add dzivkovi/ask-your-binder-skills
/plugin install ayb@askyourbinder
```

## Other agents

The skills follow the open Agent Skills format. Tested so far: Codex CLI 0.160.0 finds the topic skill when the folder `plugin/skills/systems-thinking` is copied into `.agents/skills/` in a project, and `$systems-thinking --source general <your situation>` answers with the same first line. The papers and book sources, and the other skills, are not tested outside Claude Code; the book source and the other skills rely on Claude Code's variables to find the script.

## Works with no account

```
/ayb:systems-thinking our release keeps slipping and I do not know where to start
```

With no account, the skill answers from the author's free published papers: one or two sentences on where to start, three to five steps that use your own facts, and the sources with their links. Its first line says so, for example `Source: the author's public papers, because no service address is set up on this computer.`, and its second line is the label `Not checked on this model: follow each link before relying on a statement credited to the author.` When no paper can be opened, or none covers the question, it answers from general knowledge and says so. With `--source general`, it writes a short card of your situation, names the kind of problem, offers two or three methods with a rule for choosing between them, says where it would start, and offers to run the first fifteen minutes with you; from the book, it does the same with two or three of the book's stored topic summaries, with their sources, in place of the methods.

The book is a licensed methods book on systems thinking, kept in a private binder for invited readers. The author's free papers, which the papers source reads first (it may also search the web for more of his published work), are listed in `plugin/skills/systems-thinking/references/public-works.md`.

| You type | Source used |
|---|---|
| `/ayb:systems-thinking our release keeps slipping` | The book, then the author's papers, then general knowledge: the first that works. The first line says which and why. |
| `/ayb:systems-thinking --source book our release keeps slipping` | The book only. If it cannot be read, the reply says why, names the other two sources and stops. |
| `/ayb:systems-thinking --source papers our release keeps slipping` (or `--source general`) | That source only, never another. |

`--binder <id>` chooses the binder for the other skills (`/ayb:search`, `/ayb:apply`, `/ayb:brief`, `/ayb:consult`); without it they use the last part of `AYB_URL`. `/ayb:systems-thinking` always reads its own book binder.

## Free first, paid only on a yes

With access to the book binder, the book source spends nothing until you agree.

| Step | What happens | Questions used |
|---|---|---|
| 1 | The skill reads the book's outline. Your situation is never sent to the service. | 0 |
| 2 | It reads two or three stored topic summaries and answers. First line: `Source: the book (binder toolbox, stored summaries, questions used: 0).` | 0 |
| 3 | When a topic has no stored summary, it asks: "Say yes and I will read <its label>; that uses 1 question of today's limit." | 0 |
| 4 | Only on your yes, one paid read. First line: `Source: the book (binder toolbox, a summary written on your yes, questions used: 1).` | 1 |
| 5 | To go further: "To apply the book to your facts, type `/ayb:apply --binder '<id>' <your situation>`; it uses 2 questions of today's limit." | 2 |

The public-papers source is labelled "not checked on this model": follow each link before relying on a statement credited to the author.

## Getting access to a binder

The skills that read a binder work once you have a service address and a sign-in. To ask for access to a demo binder or to the book binder, use https://magmainc.ca/systems-thinking-assistant/ . No terminal? Invited readers can also ask the book in a browser. The skills are independent work, not written or endorsed by the book's author.

The full guide, with every command, the setup and the sign-in steps: [plugin/README.md](plugin/README.md).

## Licence

MIT, see [LICENSE](LICENSE).
