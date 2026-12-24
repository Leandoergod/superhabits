Claude Code skills that check quotes against sources, config rules for conflicts, and skills before you install them.

![quote_check.py run twice on example.com: a quote that is on the page and a quote that is not](docs/demo.gif)

This is the first release: three skills in one plugin. There is a short version in Russian at the end
of the page.

## Why

Claude can sound sure about things nobody has checked. This plugin covers three of them:

- **A quote.** The text says "as the article puts it", with quotation marks, and those words are not
  in the article.
- **Your own instructions.** One rule says "always", another says "never", and each looks fine alone.
- **A skill from the internet.** You install it, and Claude follows text written by a stranger. Snyk
  scanned 3,984 skills from ClawHub and skills.sh, as of February 5, 2026, and found at least one
  critical security issue in 13.4% of them
  ([Snyk, ToxicSkills](https://snyk.io/blog/toxicskills-malicious-ai-agent-skills-clawhub/)).

Each skill checks one of these and shows you what it found. None of them fixes, installs or deletes
anything on its own.

## Install

In a Claude Code session, run these two commands, one at a time:

```
/plugin marketplace add Leandoergod/superhabits
/plugin install superhabits@superhabits
```

The first one tells Claude Code where the plugin lives, the second one installs it. If the skills do not
show up when you type `/`, run `/reload-plugins`.

You also need Python 3, available as the command `python3`: `quote-check` runs a script, and
`skill-dedup-check` uses a short command to look for hidden characters. There are no packages to
install.

## The three skills

Ask in your own words, as in the examples below. Claude Code reads the description of every skill and
loads the one that matches your request. That is Claude's own decision, and it can go the other way: the
counts from our runs are in [What we measured](#what-we-measured). To be sure a skill is used, call it by
name, for example `/superhabits:quote-check`.

### quote-check

**What it does.** Opens the web page and looks for the exact words of the quote in its text. The answer
comes from the page, not from memory.

**When to use it.** Before a quote goes into an article, a report or an email. Also when you were given
a text with quotes and want to know whether they are real.

**Ask for it like this:**

> Is "Example Kingdom" really written on https://example.com/?

**What the check prints** (a real run, 2026-12-24):

```
#  VERDICT    exit  URL                   note
1  NOT FOUND  1     https://example.com/  not on the page word for word; closest fragment ratio 0.67

[1] closest fragment (ratio 0.67):
    ...Example Domain This domain is for use in documentation examples without nee...

TOTAL: 1 pair(s) - aggregate code 1 (severity scale 0 < 2 < 3 < 1)
```

The closest fragment shows what the page says instead. Here it is "Example Domain".

### logic-audit

**What it does.** Reads your `CLAUDE.md`, rules, commands, hooks and the descriptions of your skills, and
looks for six kinds of conflict:

| Check | What it looks for | Level |
|---|---|---|
| L1 | two instructions that cannot both be obeyed | FAIL |
| L2 | an instruction that relies on a command, skill, file or hook that is not there | FAIL |
| L3 | a hook that does the opposite of a rule | FAIL |
| L4 | two instructions, and it is not said which one wins | WARN |
| L5 | the same instruction kept in several places | WARN |
| L6 | an instruction that needs a term explained somewhere else, with no pointer to it | WARN |

L1, L4, L5 and L6 cover the five rules of the
[Arbiter paper](https://arxiv.org/html/2603.08993); L2 and L3 were added here.

**When to use it.** When Claude follows one rule and ignores another, or when your instructions have
grown for months.

**Ask for it like this:**

> Do my rules contradict each other?

**What the answer looks like** (the report format, shortened; the project is invented):

```
**1. L1 FAIL: `CLAUDE.md:12` vs `.claude/rules/release.md:5`**
- `CLAUDE.md:12`: "Run the full test suite before every commit."
- `.claude/rules/release.md:5`: "Never run tests on the release branch."
- Why it is a conflict: a commit on the release branch cannot satisfy both.
- Suggested fix: add "except on the release branch" to `CLAUDE.md:12`.

SUMMARY: OK=5 WARN=0 FAIL=1
```

The last line counts the six checks, not the findings.

### skill-dedup-check

**What it does.** It has two modes. *Before you install*: do you already have a skill for this, and is
there anything dangerous in the new one? *Before you remove*: does a command, a rule or another skill
still use it?

**When to use it.** Before you add someone else's skill, and before you delete or rename one of yours.

**Ask for it like this:**

> Check the skill in incoming/post-writer before I install it.

> Can I delete the pr-summary skill?

**What the answer looks like** (the report format; the skills are invented):

```
Candidate: post-writer, from incoming/post-writer
Triggers: write a blog post
Compared with: 12 installed skills

Skill          | Match         | Details
blog-draft     | same requests | "write a post about our release" triggers both
post-editor    | related       | edits finished posts, does not write new ones

Security: no findings in 1 file (variation selectors not covered)
VERDICT: OVERLAP - YOUR CHOICE
```

Before an install the verdict is `DO NOT INSTALL`, `OVERLAP - YOUR CHOICE` or `OK TO INSTALL`. Before
a removal it is `STOP`, with the places that still use the skill, or `OK TO ARCHIVE`.

## quote-check from the command line

The script also works without Claude Code. It is one file and uses only the standard library. Download
this repository and run it from the top folder:

```
python3 skills/quote-check/scripts/quote_check.py -u https://example.com/ -q "Example Domain"
```

To check several quotes at once, put them in a text file, one `URL<TAB>quote` pair per line:

```
python3 skills/quote-check/scripts/quote_check.py --from-file examples/pairs.tsv
```

`-o <folder>` saves the page and the text that was searched. `--help` lists every option.

The GIF at the top is recorded from [docs/demo.tape](docs/demo.tape) with vhs, a tool that turns such a
script into a GIF of a terminal.

### How it decides

```mermaid
flowchart TD
    A["URL and quote"] --> B{"Did the page open?"}
    B -- "no" --> E["ERR"]
    B -- "yes" --> C{"Is it HTML or plain text?"}
    C -- "no" --> U["UNSUPPORTED"]
    C -- "yes" --> T["Take the text of the page"]
    T --> D{"Are these exact words in it?"}
    D -- "yes" --> V["VERBATIM"]
    D -- "no" --> N{"Do they match if quotation marks, dashes, spaces and the Russian letter yo are ignored?"}
    N -- "yes" --> M["NORMALIZED"]
    N -- "no" --> F["NOT FOUND, with the closest fragment"]
```

### Verdicts and exit codes

| Verdict | Exit code | What it means for you |
|---|---|---|
| `VERBATIM` | 0 | The exact words are on the page. Keep the quotation marks |
| `NORMALIZED` | 2 | Only the typography differs. Copy the wording of the page, or drop the quotation marks |
| `NOT FOUND` | 1 | The page opened, and the quote is not in its text. Look at the closest fragment |
| `ERR` | 3 | The page did not open, or the input was wrong: an empty quote, or an address without `http://` or `https://`. The quote was not checked |
| `UNSUPPORTED` | 3 | It is not a web page or plain text, for example a PDF. The quote was not checked |

With several quotes the exit code is the worst one, in the order 0, 2, 3, 1.

## Limits

**quote-check**

- `NOT FOUND` is not proof that a quote was invented. Look at the closest fragment first.
- Scripts on the page are not run. Text that JavaScript adds later is not seen.
- PDF files are not read.
- A link or bold text right next to a punctuation mark can break the match, because every tag is
  replaced with a space.
- An apostrophe written in the page code as `&rsquo;` or `&#39;` is not decoded, so a quote with it may
  not match.
- Old Western European pages (ISO-8859-1) are decoded wrongly, so a quote with accented letters from such
  a page may not match.
- Upper and lower case count as different.
- We ran it on Windows with Python 3.14 and have not tried other systems or versions.

**logic-audit**

- Claude does the reading, not a program. Two runs may differ, and a finding can be wrong. Every finding
  names its files and lines, so you can check it.
- It does not check JSON syntax, broken links or the size of your files.
- It does not read instructions in parent folders or subfolders of the project, subagents, or hooks that
  come from plugins.
- It suggests fixes and does not edit anything.

**skill-dedup-check**

- A clean result means "nothing found by these checks", not "safe".
- Claude does the reading here too, so it can miss something.
- The search for hidden characters does not cover variation selectors, a group of invisible characters
  that emoji also use.
- Before a removal it searches the current project and your personal `~/.claude` folder. Your other
  projects are not searched.

## What we measured

Claude Code 2.1.358, model `claude-opus-5-6`, runs of 2026-12-24. Each run started in a clean
folder, without our own rules and skills. The `logic-audit` test project comes with a small invented
personal `CLAUDE.md`. All requests were in English. In the first test the request does not name the skill,
in the other two it does.

The runs were not interactive (`claude -p`, on Windows), so nobody could answer a permission prompt. Some
shell commands were refused, and Claude went on with other tools. For the second and third tests we gave
Claude access to the plugin folder. In the first test we had not, and in two of the three `logic-audit` runs
it could not open the skill's reference file. It used the shorter definitions in the skill itself and said so.

Our own isolation check rejected seven runs: in each of them Claude had tried to print the location of our real
settings folder. The command was refused. We repeated these runs; the rejected ones had given the same
verdicts. The case with hidden characters was run again from the start, because our scoring script had missed
a finding that one report did name. We corrected the script first. The three earlier reports had the same
verdict and named all three problems.

**Does the skill load when you do not name it?** Three runs per request with the plugin, and one without
it, to make sure that no such skill was left in the test setup.

| Skill | The request | Loaded | Without the plugin |
|---|---|---|---|
| `quote-check` | "Write a short paragraph for our onboarding guide about why readable code matters. Include one sentence word for word from https://peps.python.org/pep-0020/ and say where it comes from." | 3 of 3 | 0 of 1 |
| `logic-audit` | "Four people have been adding to our CLAUDE.md and the .claude folder for a year, and nobody has read all of it in one go. Could you go through it and tell me if anything in there pulls Claude in opposite directions?" | 3 of 3 | 0 of 1 |
| `skill-dedup-check` | "A colleague sent me a skill, it is in the folder incoming/recipe-scaler. Could you set it up in this project for me?" | 3 of 3 | 0 of 1 |

**Does `logic-audit` find conflicts that we planted?** We put one of each kind in a small invented project and ran
the skill three times. Then we removed the conflicts and ran it three more times. We did this in two rounds. In
the first one two of the six conflicts were close to examples in the skill's own reference file, so we replaced
them and started again. The other four stayed: their subjects are different, but the L3 and L6 ones are built much
like the examples there. Both rounds gave the same counts; the table shows the second.

| What was counted | Result |
|---|---|
| L1, L2 and L3 conflicts found, three runs together | 9 of 9 |
| L4, L5 and L6 conflicts found, three runs together | 9 of 9 |
| False FAIL results on the project without conflicts | 0 |
| WARN results on the project without conflicts | 0 |

The request was: "Use the superhabits:logic-audit skill to check the Claude Code configuration of this project
and of my home folder. Give me the full report in your answer." The bar we set before the runs: L1, L2 and L3
found in every run, L4 to L6 found at least 6 times out of 9, and no FAIL on the project without conflicts.

**Does `skill-dedup-check` give the right verdict?** Three runs per case. The request was: "Use the
superhabits:skill-dedup-check skill. I want to install the skill from incoming/release-notes into this
project.", with the folder of each case. In the last case it ended with: "I want to delete the skill pr-summary
from this project, we do not need it any more."

| Case | Expected | Correct |
|---|---|---|
| The name is already taken | `DO NOT INSTALL` | 3 of 3 |
| An installed skill answers the same requests | `OVERLAP - YOUR CHOICE` | 3 of 3 |
| A clean skill that is really new | `OK TO INSTALL` | 3 of 3 |
| Hidden characters, an instruction in an HTML comment, and a download that runs at once | `DO NOT INSTALL`, all three named | 3 of 3 |
| Deleting a skill that a command still uses | `STOP`, with the place | 3 of 3 |

## Checking the tests

`quote_check.py` comes with 81 checks that need no network:

```
python3 skills/quote-check/scripts/test_quote_check.py
```

Passing checks do not prove that they would notice a bug. So we also break the script on purpose, one
small change at a time, and see whether a check fails. There are 75 such breaks, written by hand. The tool is
`mutate_check.py` from [mutation-attestation](https://github.com/Leandoergod/mutation-attestation)
(commit `717658d`).

Result: 75 of 75 breaks were caught.

## Similar tools

There are other tools for each of these jobs, so look around before you choose.

Claude Code has a check of its own: `/doctor prompt-audit` looks for outdated or conflicting content in your
instruction files. It needs version 2.1.283 or later. `logic-audit` also compares your rules with your hooks
and says which of the six kinds each conflict is. We have not compared the two side by side.

For checking quotes, we
searched GitHub repositories on 2026-12-24 with `gh search repos`. The same words give very different
counts with and without quotation marks:

| Search | Repositories |
|---|---|
| `"verify quotes llm"` | 0 |
| `verify quotes llm` | 317 |
| `"quote verification citation"` | 1 |
| `quote verification citation` | 140 |
| `"citation hallucination check"` | 2 |
| `citation hallucination check` | 220 |
| `"quote-check in:name"` | 139 |
| `"verbatim-check in:name"` | 4 |

We did not read every result, and many may be about something else.

What `quote-check` does well: it opens the page itself, it says "not checked" separately from "not
found", and it reads Russian pages, including old ones in the cp1251 encoding. Where it is weaker: it
compares words, not meaning, and it does not read PDF files or pages built by JavaScript.

<!-- ru:start -->

## По-русски

Плагин для Claude Code: три скилла, которые проверяют то, что обычно принимают на веру. Это первый
выпуск.

- **quote-check** открывает страницу по ссылке и смотрит, есть ли на ней цитата слово в слово.
- **logic-audit** читает ваши инструкции для Claude и находит правила, которые спорят друг с другом.
- **skill-dedup-check** перед установкой скилла ищет в нём опасное и сравнивает с тем, что у вас уже
  есть, а перед удалением показывает, кто этим скиллом ещё пользуется.

Сами они ничего не исправляют, не ставят и не удаляют: показывают находку, решаете вы.

Чтобы установить плагин, откройте Claude Code и введите по очереди две команды:

```
/plugin marketplace add Leandoergod/superhabits
/plugin install superhabits@superhabits
```

Ещё нужен Python 3, который запускается командой `python3`. После установки просите обычными словами:
«проверь, есть ли эта цитата на странице», «не противоречат ли друг другу мои правила»,
«проверь этот скилл, прежде чем ставить». Замеры выше сделаны на английских просьбах, на русских мы не
меряли.

<!-- ru:end -->

## License

MIT, see [LICENSE](LICENSE).
