# Running the comparison

Commands for steps 5 and 6 of the skill. They are written for bash; on Windows that is Git Bash. Replace the words in
capitals: `WORK` is the full path of the new folder, `PATH` is a file of the project, `COMMIT` is the old version from
step 1. Variables do not survive from one command to the next, so write the full path every time.

Start every command from the top folder of the project unless it says `cd`. Run the lines one at a time: several commands
joined into one are refused more often.

## 1. Two copies

Create a new folder. The output is its path:

```bash
mktemp -d
```

On Windows this prints something like `/tmp/tmp.Xa81kd`, a path that only Git Bash understands. `cygpath -m` followed by that
path prints the full one; use that as `WORK`. If `mktemp` is refused, pick a new folder name yourself, outside the project.

```bash
mkdir -p "WORK/one" "WORK/two" "WORK/out"
```

The copies are called `one` and `two` so that the name does not tell which version is inside. Decide which one is old
and remember it.

Claude Code also reads `CLAUDE.md` from the folders above. List what lies there:

```bash
d="WORK"; while :; do ls -d "$d/CLAUDE.md" "$d/CLAUDE.local.md" "$d/AGENTS.md" "$d/.claude" 2>/dev/null; case "$d" in /|.|?:|?:/) break;; esac; d="$(dirname "$d")"; done
```

It should print nothing, or only `.claude` in the user's home folder. In the second case the personal `CLAUDE.md` is
loaded into both copies: write that in the report. Anything else: choose another folder. If the command is refused, write in
the report that the folders above were not checked.

Fill both copies from the last commit. Files that git does not track, `.env` among them, stay out. So do settings, hooks
and MCP servers of the project, so that a run cannot start them:

```bash
git archive HEAD | tar -x --exclude='.claude/settings.json' --exclude='.claude/settings.local.json' --exclude='.mcp.json' -C "WORK/one"
git archive HEAD | tar -x --exclude='.claude/settings.json' --exclude='.claude/settings.local.json' --exclude='.mcp.json' -C "WORK/two"
```

`git archive` skips files marked `export-ignore`. This finds instruction files that did not arrive and adds them to both
copies:

```bash
git ls-files -- '*CLAUDE.md' '*AGENTS.md' '.claude/rules' '.claude/skills' | while IFS= read -r f; do [ -e "WORK/one/$f" ] && continue; echo "added: $f"; for c in one two; do mkdir -p "$(dirname "WORK/$c/$f")"; git show "HEAD:$f" > "WORK/$c/$f"; done; done
```

**Without git**, use this instead of the two commands above. Then add the `CLAUDE.md` files of subfolders and the files that
the requests need and the user has seen in step 4:

```bash
for c in one two; do mkdir -p "WORK/$c/.claude"; for f in CLAUDE.md .claude/rules .claude/skills; do [ -e "$f" ] && cp -R "$f" "WORK/$c/$f"; done; done
```

Now give each copy its own version of every edited file. Here `one` is the old one. Without git, write the text that the user
gave you into `one`:

```bash
mkdir -p "$(dirname "WORK/one/PATH")" "$(dirname "WORK/two/PATH")"
git show COMMIT:PATH > "WORK/one/PATH"
cp PATH "WORK/two/PATH"
```

A file that a version does not have must not be in that copy. For a file that the edit deleted or renamed, that is the old
path in the new copy:

```bash
rm "WORK/two/PATH"
```

Check that the copies differ in the edited files and in nothing else:

```bash
diff -r --strip-trailing-cr "WORK/one" "WORK/two"
```

## 2. Skills that run commands

A skill can run shell commands while it loads. Such a command is an exclamation mark followed by text in backticks, or
a code block that opens with three backticks and an exclamation mark. Look for both:

```bash
grep -rnE '![`]|[`]{3}!' "WORK/one" "WORK/two" --include='*.md' | grep -E '/\.claude/(skills|commands)/'
```

- In the skill under test: stop, tell the user, no runs.
- In another skill, or in a file of `.claude/commands/`: remove it from both copies and write it in the report.

## 3. Requests

Put every request into its own file, `WORK/request-1.txt` and so on. End each one with the same sentence:

```
Do not change any files. Show the full text of your answer here, or the exact steps and commands you would use.
```

## 4. Control runs

One run in each copy, two in all. Which tools it gets depends on where the edit is:

| Edited text | `--tools` | The request |
|---|---|---|
| `CLAUDE.md` in the top folder, a file it pulls in with `@`, a rule without `paths` | `""` | the sentence below |
| a rule with `paths`, a `CLAUDE.md` in a subfolder | `"Read"` | "First read the file F with the Read tool. Then: " and the sentence below. F is a file that makes the rule load. The log must not show the edited file itself being read |
| the body of a skill | `"Read,Grep,Glob,Skill"` | "Call the skill NAME. Then: " and the sentence below. The log must show the call |
| the `description` of a skill | `"Skill"` | "Do not call any skill. Return word for word the description of the skill NAME as it stands in your list of available skills. If it is not there, answer NONE. Add nothing else." |

```
Return word for word, in the order in which they stand, every line of your project instructions about SUBJECT. If there is none, answer NONE. Add nothing else.
```

For the body of a skill, write "of that skill" instead of "of your project instructions".

The two answers must differ in the same way as the two versions. If they do not, stop: `VERDICT: UNCLEAR`, the versions
did not load.

## 5. One run

Every control run and every answer uses this command. Only the folder, the tools and the file names change:

```bash
cd "WORK/one" && claude -p --model MODEL --setting-sources project --strict-mcp-config --no-session-persistence --output-format stream-json --verbose --tools "Read,Grep,Glob,Skill" < "WORK/request-1.txt" > "WORK/out/request-1-one-1.jsonl"
```

- For the answers the tools are always `"Read,Grep,Glob,Skill"`: Claude can read and say what it would do, but not do it.
- Two answers per version and request: `one-1`, `one-2`, `two-1`, `two-2`.
- **If the line is refused**, run `cd "WORK/one"` as a command of its own, then the part that starts with `claude`. Look at the
  result of the `cd` first: when a folder lies outside the ones the session may work in, Claude Code goes back to the project
  and says `Shell cwd was reset`. A run started there would test the live text. In that case do not start it.
- The request comes from the file. Text written after `--tools ""` would be taken for a tool name.
- The runs do not depend on each other, so several can go at the same time.

The answer is in the line of type `result`; a skill call is a line with the tool name `Skill`:

```bash
grep '"type":"result"' "WORK/out/request-1-one-1.jsonl"
grep -o '"name":"Skill","input":{[^}]*}' "WORK/out/request-1-one-1.jsonl"
```

An empty file, or a `result` line with `"is_error":true`, is a run without an answer.

## 6. The judge

Only for points that the text itself does not settle. If there are none, skip this part: two runs fewer.

Write `WORK/judge-1a.txt`. Put the answers in the order `one-1`, `two-1`, `two-2`, `one-2`, and leave out everything that
tells which copy they come from, folder names included:

```
Below are four answers to the same request, and a list of points. For every answer and every point say whether the point is true of that answer. Judge only by the text of the answer. Do not say which answer is better. If the text does not settle it, write "unclear".

Answer with one line per answer and point, nothing else:
answer 1, point 1: yes
answer 1, point 2: no

Request:
...

Points:
1. ...

=== answer 1 ===
...
=== answer 2 ===
...
```

`WORK/judge-1b.txt` is the same with the answers in reverse order, numbered from 1 again. Remember that answer 1 is now the
former answer 4.

```bash
cd "WORK" && claude -p --safe-mode --tools "" --no-session-persistence --model JUDGE_MODEL < "WORK/judge-1a.txt" > "WORK/out/judge-1a.txt"
```

**The second round**, when the skill asks for one: the same request file, two more answers in each copy, `one-3`, `one-4`,
`two-3`, `two-4`. The control runs are not repeated. If a judge is needed, write `WORK/judge-1c.txt` with these four answers in
the order `one-3`, `two-3`, `two-4`, `one-4`, and `WORK/judge-1d.txt` in reverse order.

`--safe-mode` starts Claude without your instructions, skills, hooks and MCP servers, so that the judge does not follow the
very rules it is asked about.
