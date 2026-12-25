# Checklist for tech-scout

Used in step 4 of the skill. Five groups of questions, then the claims. For every answer keep the place where
you saw it: a file and line, or an address. No answer found: write `not checked: <why>`.

Many of these questions are also in the OpenSSF
[Concise Guide for Evaluating Open Source Software](https://best.openssf.org/Concise-Guide-for-Evaluating-Open-Source-Software),
which is longer and worth reading before a serious dependency.

## 1. Upkeep

- When was the last commit, and the last release? Older than 12 months is a failed check.
- How many people make the commits? One person is a risk to name, not a reason to refuse.
- Do issues get answers?
- Does the version start with 0, or say alpha or beta?

## 2. License and origin

- Is there a license, and does it allow this use, for example paid work?
- Is this the original project, or a copy with a similar name? Follow the link from the project's own site.
- Who is behind it: a person, a company, nobody you can name?
- Is it the program itself, or only a client for a paid service somewhere else?

## 3. Security

- Are there known vulnerabilities in the current version? Look at the project's security page.
- What does it ask for: keys, access to files, a network connection? Does the task need that?
- What do the install scripts do? Read them, do not run them.
- For a public GitHub project, [Scorecard](https://scorecard.dev) may have an automatic score, 0 to 10 for each of
  its checks. A low score is a question to look into, not a verdict.

## 4. Quality

- Is there enough documentation to start without guessing?
- Are there tests, and do they run automatically?
- Does it say what changed between versions, and what breaks?

## 5. Fit

- Which of the user's needs does it cover? List them and mark each one.
- What does it need to work here: the operating system, a runtime, another service?
- Who will look after it in this project, and how hard is it to remove?
- How much work would a small version of your own be?

## Check the claims

Pick the claims that make the tool attractive, from its README or from the post that led to it. Check each one:

| Claim | What to check |
|---|---|
| "By a famous author" | Does the repository say so: its owner, the license, the commits? A post that shares a link is not authorship |
| "Does everything in the list" | Is each feature in this project's own documentation? A post can mix two products |
| "10 times faster", "saves half" | What was measured, against what, and by whom? A number with no method stays `not confirmed` |
| "Free" | Is a paid key required? Is the license free for this use? Is the feature you need only in the paid plan? |

Put every checked claim in the report with one of three marks: `confirmed`, `not confirmed` or `false`.
