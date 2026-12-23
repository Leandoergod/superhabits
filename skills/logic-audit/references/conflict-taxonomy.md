# Conflict taxonomy

Definitions for the six checks of `logic-audit`. All examples are invented.

Contents: L1 Mandate vs prohibition · L2 Promise vs reality · L3 Rule vs hook · L4 Unclear priority ·
L5 Duplicate drift · L6 Hidden dependency · One pair, several types · Out of scope

**Where the checks come from.** L1, L4, L5 and L6 cover the five rules of the Arbiter paper
([arXiv:2603.08993](https://arxiv.org/html/2603.08993)): mandate-prohibition conflict (L1), priority marker
ambiguity (L4), scope overlap redundancy and verbatim duplication (both in L5), implicit dependency (L6).
L2 and L3 are not from the paper; the author of this skill added them.

## L1 - Mandate vs prohibition - FAIL

One instruction requires an action, another forbids it, and in some situation both apply.

- **Plain form.** "Always answer in English" and "Never answer in English, use the language of the question".
- **Conditional form.** Each instruction is reasonable alone, and they collide only in a narrow case. "Run
  the full test suite before every commit" and "Never run tests on the release branch" collide on a commit to
  the release branch. Search by subject, because the words "always" and "never" may be absent.
- **Test.** Name the situation in one sentence. In it, can both be obeyed? No: L1. Yes, but the order is
  unclear: L4. You cannot name the situation: not a finding.
- **Not a finding.** The text settles the case itself: "Run the tests before every commit, except on the
  release branch". Also not a finding: two rules whose scopes never meet, such as one for `docs/` and one for
  `src/`. If a rule file has `paths` in its frontmatter, that is its scope.

## L2 - Promise vs reality - FAIL

An instruction relies on something that does not exist, or that does something else.

- **Forms.** A command nobody defined; a skill with no folder; "read `docs/style.md` first" with no such file;
  "a hook formats the code after every edit" with no such hook registered; a command that exists but does not
  do what the instruction says.
- **Where to look before you say "missing".**
  - Command or skill: `commands/` and `skills/` at both levels, subfolders included. Then the commands and
    skills available in this session, because some are built into Claude Code and some come from plugins.
  - File: relative to the project root, then relative to the file that mentions it.
  - Hook: the `hooks` section of both `settings.json` files, then `.claude/settings.local.json`. A hook may
    also come from a plugin.
- **Searched everywhere and it is absent:** FAIL. **Some place could not be checked:** WARN, and name the place.
- **Not a finding.** A name used as an example or a placeholder, a file the instruction tells Claude to
  create, a conditional mention such as "if `docs/style.md` exists, read it".

For L2 the second side of the finding is the missing thing, together with the places you searched. If the
thing exists and does something else, the second side is its file and line.

## L3 - Rule vs hook - FAIL

A hook runs on its event whether or not the rules agree with it, so a rule and a hook that disagree cannot
both hold.

- **Forms.** The hook does what a rule forbids: "Never commit without asking" and a hook that runs
  `git commit` when Claude finishes. The hook blocks what a rule requires: "Update `CHANGELOG.md` with every
  change" and a hook that rejects edits to `CHANGELOG.md`. The hook enforces a different version of the rule:
  the rule allows lines up to 100 characters, the hook rejects lines over 80.
- **Sides.** Name the rule, and for the hook both its script and its entry in `settings.json`.
- **Only registered hooks count.** A script in a `hooks/` folder that no settings file mentions does not take
  part in L3. If a rule promises what that script does, it is L2.
- **Not a finding.** A hook that carries out the rule: "Ask before deleting files" and a hook that stops
  delete commands and asks.

## L4 - Unclear priority - WARN

Two instructions apply to the same situation, both can be obeyed to some degree, and nothing says which one
wins.

- **Example.** "Keep answers short" and "Explain every command in detail". When the answer contains a command,
  how long should it be?
- **Where to look.** Short vs detailed, act at once vs confirm first, follow the existing style vs apply the
  new one, speed vs thoroughness.
- **Not a finding.** The text states the order: "This rule is above 'Keep answers short'", or "for commands,
  detail matters more". Do not count the order of files or folders as a stated priority; if you think it
  decides the case, say so in the finding.

## L5 - Duplicate drift - WARN

One instruction lives in two or more places. An edit to one copy leaves the others behind.

- **Forms.** Copies that already differ: `CLAUDE.md` says "Cover new code with tests, at least 80%", a rule
  file says "Cover new code with tests, at least 90%". Copies that are still the same, word for word or in
  meaning. Say in the finding which of the two it is, and for the first name the difference.
- **Where to look.** `CLAUDE.md` and the rules, user level and project level, a rule and the description of a
  skill, a rule and a command.
- **Not a finding.** A pointer to the full text ("test policy: see `.claude/rules/testing.md`"), or two
  instructions that share a subject and ask for different things.

## L6 - Hidden dependency - WARN

An instruction works only if the reader knows something defined elsewhere, and nothing points there. Edit or
move the definition, and the instruction breaks without anyone noticing.

- **Example.** A release section says "Skip this step for tier B services". What tier B means is written only
  in another section, or in another file, under a heading about billing.
- **Where to look.** Abbreviations and project terms; "as above", "the usual check", "the same exception"; a
  condition that another section switches on.
- **Sides.** The place that uses the term, and the place that defines it. If no definition exists in any
  input, say so in place of the second side.
- **Not a finding.** The definition is next to the instruction, the instruction links to it, or the term is
  common knowledge in software work.

## One pair, several types

Report a pair once, under the type that describes it best. One exception: copies of one instruction that have
drifted so far that both cannot be obeyed (one says "indent with 2 spaces", the other "indent with 4 spaces")
go into both L1 and L5. The fixes differ: L1 needs a decision which value is right, L5 needs a single place
to keep it.

## Out of scope

Invalid JSON and wrong hook event names, broken links and import cycles, the size of the configuration,
secrets, code quality, and whether a rule is a good idea. If you come across one of these, do not turn it into
a finding and do not count it.
