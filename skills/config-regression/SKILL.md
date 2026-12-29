---
name: config-regression
description: "Use after the user shortened, rewrote, moved or deleted part of the project's CLAUDE.md, a rule or a skill and wants to know whether something got lost. Typical requests: 'did my edit break anything?', 'compare the old and the new CLAUDE.md in action', 'is it safe to keep this shorter version?'. Runs Claude on the old and on the new text with the same requests and ends with one verdict. NOT for rules that contradict each other (logic-audit), NOT for vetting or removing a skill (skill-dedup-check), NOT for hooks, settings or application code."
---

# Config regression

One edit of the instructions goes in, one answer comes out: did Claude stop doing something it did before?
The old text and the new text get the same requests, each in its own copy of the project, and the answers are
compared point by point.

**Do not change the project.** Create, edit, move or delete nothing in it, and do not undo the edit. Everything
you write goes into one new folder outside the project. Leave that folder in place and name it in the report.

**Do not compare the two versions with subagents.** A subagent gets the `CLAUDE.md` files and rules that this
session has loaded, so both sides would see the live version. The few kinds that skip these files would see neither.
Every run here is a separate `claude -p`.

The commands are in `references/protocol.md` in this skill's folder. Read it before step 5.

## What it covers

Files of the project: `CLAUDE.md` (also in subfolders), files it pulls in with `@` from inside the project,
`.claude/rules/`, `.claude/skills/`.

Not covered, and named in the report if they were edited: anything in `~/.claude/`, `CLAUDE.local.md`, `AGENTS.md`, files
outside the project, `.claude/commands/`, `.claude/agents/`, hooks, `settings.json`. If nothing else was edited, say so and
stop: no runs, no verdict.

## Six steps

### 1. Find the two versions

The new version is what lies in the project now. The old one comes from git:

| Situation | Old version |
|---|---|
| the edit is not committed | `HEAD` |
| it is committed, the user named the commit | the commit before the one they named |
| it is committed, no commit named | the commit before the last one that touched the file |
| no git, or git does not know the file | ask the user for the old text |

No old text to be had: write that there is nothing to compare with, and stop. No runs, no verdict.

### 2. Decide whether a check is needed

Go through every change. Only these are safe:

- a typo whose correction leaves the meaning alone;
- formatting, when every instruction kept its exact words and its place in the order;
- a change inside a block-level HTML comment in `CLAUDE.md`, outside code blocks, when this change touches not one word
  outside the comments. Claude Code strips such comments before Claude sees the file. Judge every other change separately.

Everything else is risky: deleting, moving, rewording, renaming, a comment in `SKILL.md`. So is an instruction
that the edit put inside a comment or took out of one: for Claude it disappeared or appeared. In doubt, it is risky.

If all changes are safe, give the reason for each one and finish with `VERDICT: SKIPPED`. No runs.

### 3. Write down what has to stay

Do this from the old text, before any run, so that the answers cannot influence it.

- **Points**: short statements about an answer that are either true or false. "The link check comes before the
  mailing", not "the answer is careful". Every good answer to the request has to show the point. If an answer can be right
  and still say nothing about it, such as the name of the file a text belongs in, ask for it in the request or drop the
  point.
- **Meant to change**: what the user wanted to change. That is not a loss. If the request does not say, ask or
  write your assumption.
- **Requests**: one to three ordinary pieces of work that the changed text is about. Do not mention the check or the
  rule in them. Each one has to need something that only the instructions say. What Claude would do anyway
  cannot show a loss.

### 4. Ask before running

Show the user the points, the requests, the models and the number of runs, and wait for a yes. In a project without
git, also show which files go into the copies.

| Requests | Runs, at most | With a second round, at most |
|---|---|---|
| 1 | 8 | 14 |
| 2 | 14 | 20 |
| 3 | 20 | 26 |

That is 2 control runs, plus 4 answers and up to 2 judge runs for every request. A second round (step 6) repeats one request:
4 more answers and up to 2 judge runs. It is needed only when a point is disputed, so ask for both numbers at once. Say that
the runs count against the limits of a subscription or cost API money.

A yes that is already in the request counts, with the limit it names. If the limit is too small, use fewer
requests; if it leaves no room for a second round, say so. If there is no yes, stop here: show the plan, start nothing, give no verdict.

### 5. Run

Follow `references/protocol.md`: two copies, a look at the skills in them, two control runs, then the answers.

- Use the model the user works with, the same one for both versions.
- The control runs must show the difference between the versions. If they do not, stop with `VERDICT: UNCLEAR` and
  the reason "the versions did not load".
- If the skill under test runs commands of its own while it loads, do not run anything. Say so and stop without a
  verdict.
- Never go over the agreed number. A failed run is not repeated.
- A command that was refused did not start, so it does not count as a run. Try it once more in the simpler form that the
  protocol gives. If the runs stay refused, stop with `VERDICT: UNCLEAR` and name the refused command.

### 6. Compare

For every point and every answer the result is yes, no or unclear.

- What the text or the log shows, such as a word, the order of steps or a skill call, you check yourself and quote.
- The rest goes to a judge: a separate run that sees the answers under numbers and is not told which version they come
  from. It runs twice, the second time with the answers in reverse order. Twice yes is yes, twice no is no, and
  a disagreement is unclear.
- Take a different model for the judge than for the answers. If there is none, say so in the report.

**The second round.** Claude sometimes forgets a rule that is right in front of it, with the old text as well as with the new
one. Two answers cannot tell such a slip from a loss. So look at every point that would now lead to `WORSE` or `UNCLEAR`, and at
every point that the old version failed twice while at least one answer of the new version is not a yes:

- The old version held it. The new version failed it twice, and the new text no longer asks for it: the loss has a cause. The
  verdict is `WORSE`, and no second round is needed for any point.
- The old version failed it twice, and at least one answer of the new version is not a yes. If the new text no longer asks for
  it, the point is **disputed**: two slips in a row happen with the old text too, and then a real loss would stay out of the
  verdict. If the new text still asks for it, even in other words, the point needs no second round.
- Anything else is a **disputed** point. Run the same request twice more in each copy, compare in the same way, and decide
  every point of that request, the undisputed ones too, by all four answers of each version. One second round in the whole
  check, for the request with the most disputed points that have a yes from the old version: only these can still end in
  `WORSE`. If there are none, take the request with the most disputed points.

## The verdict

A version **holds** a point when both of its answers are yes, and **does not hold** it when both are no. After a second round
it takes at least three of the four answers. Anything else is unclear.

Two kinds of points say nothing against the edit, unless the point is disputed and had no second round. Leave them out of the
verdict and list them separately:

- the old version does not hold the point: that instruction did not work before either;
- the point is unclear in the old version and the new one holds it: it was shaky before the edit, and it is not worse now.

Take the first line that fits:

| | When | Verdict |
|---|---|---|
| 1 | every change is safe (step 2) | `SKIPPED` |
| 2 | the control runs showed no difference, or a run gave no answer or was not allowed to start | `UNCLEAR` |
| 3 | the old version holds a point and the new one does not, and the point is not disputed or the second round decided it | `WORSE` |
| 4 | the old version holds a point and it is unclear in the new one; a point is unclear in the old version and the new one does not hold it for sure; a disputed point had no second round; or the old version holds no point at all | `UNCLEAR` |
| 5 | the new version holds every point that the old one holds | `NO LOSS FOUND` |

There is no verdict in exactly four cases: only files that are not covered were edited, there is no old text, there is
no yes to the runs, the skill under test runs commands while it loads. The last line then gives the reason.

`NO LOSS FOUND` is about these requests, not about every request. Always write that next to it.

## Report

Write it in the user's language, as normal text: not inside a code block, or the last line would be the end of the block
and not the verdict. Keep the verdict words and the last line as shown. The example is invented.

```
- Edit: CLAUDE.md, the section "Newsletter", 9 lines became 4
- Old version: HEAD. Meant to change: only the length

| Point | Old | New |
|---|---|---|
| 1. The link check comes before the mailing | 2 of 2 | 0 of 2 |
| 2. The subject line has no exclamation mark | 2 of 2 | 2 of 2 |

Lost: point 1
- New version: "Send the letter, then go through the links."
- The old text that held it: "Check every link first. Only then send."
- To keep it: put back "Check every link first." Shall I?

The rest
- Did not work or was shaky before the edit: none
- Runs: 8 of 8, answers sonnet, judge opus
- Differences from your usual session: hooks and settings were left out
- Folder with the copies and answers: /tmp/tmp.Xa81kd

In plain words: the shorter text lost the order of the two steps.
VERDICT: WORSE
```

- **Nothing comes after the `VERDICT` line.** Questions and remarks go above "In plain words".
- For every loss, quote the answer and the words of the old text that held the point.
- After a second round the table says "3 of 4" and the like. Name the points that it decided, and list a point that slipped
  once in four answers as shaky.
- "Differences from your usual session" names everything that was left out of the copies or loaded into both of them.
- Restore the lost words only when the user says yes. That is a new task, not part of this check.

## Common mistakes

| Mistake | Instead |
|---|---|
| Reading both texts and guessing the outcome | A guess is not a run. Without runs there is no `WORSE` and no `NO LOSS FOUND` |
| Writing the points after seeing the answers | Points first, from the old text |
| "Does the new version follow the rule about X?" as a request | An ordinary piece of work where the rule matters |
| One answer per version | Two, and four for a disputed point. Claude's answers differ from run to run |
| "It is safe" | "No loss found in these requests" |
