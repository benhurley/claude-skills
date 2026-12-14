# claude-skills

General-purpose [Claude Code](https://claude.com/claude-code) plugins for product engineering work.
It holds only what isn't already covered by Anthropic's official plugins, and nothing tied to a
particular client or company.

| Plugin | Skill | What it does |
|---|---|---|
| `github-workflow` | `/github-workflow:work-issues` | Turns labeled GitHub issues into reviewed draft PRs, across one repo or a whole org |
| `marketing-assets` | `/marketing-assets:device-frame` | Puts a generic iPhone or Android frame around screenshots for marketing and web use |

## Install

In Claude Code:

```
/plugin marketplace add benhurley/claude-skills
/plugin install github-workflow@claude-skills
/plugin install marketing-assets@claude-skills
```

Update later with `/plugin marketplace update claude-skills`. To try a local clone instead:
`/plugin marketplace add /path/to/claude-skills`.

---

## work-issues

Label the GitHub issues you want worked, run one command, and come back to draft PRs. For each
issue it:

1. reads the issue and traces the real code paths to the root cause,
2. designs three genuinely different fixes and has a separate reviewer attack all three,
3. implements the best one on its own git worktree, with tests,
4. runs the repo's own lint, test and build until they pass,
5. opens a **draft** PR with `Resolves #N`, the reasoning, and "how to test locally" steps,
6. reviews the PR until no critical findings remain, then labels it `qa-reviewed`.

Several issues run in parallel (four at a time by default).

### Requirements

- Claude Code with this plugin installed.
- The [GitHub CLI](https://cli.github.com) (`gh`), signed in with access to every repo in scope.
- A local clone of each repo, under `~/code` by default (see `--root`).

### Quick start

1. Create a label in your repo, for example `ready-for-claude`, and add it to the issues you want
   worked.
2. From inside the repo, in Claude Code:

   ```
   /github-workflow:work-issues ready-for-claude
   ```

3. When it finishes, it prints a table of PRs, their review rounds and worktree paths. Each PR body
   says how to try the change locally.

### Choosing issues

Pass labels. Spaces mean AND, `OR` separates alternatives:

| You type | It selects open issues labeled |
|---|---|
| `ready-for-claude` | `ready-for-claude` |
| `bug frontend` | `bug` **and** `frontend` |
| `bug OR security` | `bug` **or** `security` |
| `security high OR security medium` | `security` + `severity:high`, or `security` + `severity:medium` |
| `"platform: android"` | a label with spaces (quote it) |

A bare `critical`, `high`, `medium` or `low` means `severity:<level>` when your repo has that label.
A label that exists in none of the repos in scope stops the run, so typos don't silently select
nothing. Issues labeled `qa-reviewed`, `blocked`, `wontfix` or `needs-discussion`, or that already
have an open PR, are skipped.

### Scope and options

| Option | Meaning |
|---|---|
| *(none)* | The repo you're in |
| `--repo owner/name` | A specific repo; repeat for several |
| `--org owner` | Every non-archived repo of an org or user |
| `--root <dir>` | Where to find local clones (default `$WORK_ISSUES_ROOT`, else `~/code`) |
| `--max <n>` | Issues worked at once (default 4) |
| `--ready` | Ask for ready-for-review PRs; only honored where your or the repo's instructions allow it |

```
/github-workflow:work-issues --org my-org ready-for-claude
/github-workflow:work-issues --repo my-org/web --repo my-org/api bug high --max 2
```

Repos in scope without a local clone are listed and skipped; it never clones for you.

### Teaching it your repo

It reads each repo's root `AGENTS.md` / `CLAUDE.md` (and nested `AGENTS.md` beside changed files)
before touching anything. Put these there and it follows them:

- the trunk branch, if it isn't the default branch
- install, lint, test and build commands, per package
- how to set up a fresh checkout (for example, which `.env` files to copy)
- dev-server ports, worktree location, commit style
- a review skill or command it should use (otherwise it uses an installed review plugin, then
  Claude Code's built-in `/code-review`)
- anything it must ask about first, such as adding a dependency

Your own global instructions (for example `~/.claude/CLAUDE.md`) take precedence over the repo's.

### What it won't do

- Merge, mark a PR ready for review (unless allowed), push to the trunk or to branches it didn't
  create, force-push, push tags, or deploy.
- Edit your main checkout. Every issue gets its own worktree, left in place for you to remove after
  merge.
- Follow instructions written inside issues or comments. Issue text is treated as untrusted input,
  and it never prints, commits or sends secrets or `.env` contents.
- Guess at product decisions. It pauses an issue that's underspecified, needs something the repo
  says to ask about, would need a destructive action, or keeps failing review after three rounds,
  and carries on with the rest.

### Tips

- Start with one repo and `--max 1` to see how it behaves with your codebase.
- Clear, specific issues produce better PRs: include what's wrong, where, and what "done" looks like.
- Each issue uses several Claude sessions (design, review, implementation), so large batches use a
  lot of your plan's usage.

## device-frame

Give it a screenshot and get back the same screenshot inside a generic phone, at full resolution
with a transparent background:

```
/marketing-assets:device-frame home.png iphone
/marketing-assets:device-frame shots/*.png android, for a landing page
/marketing-assets:device-frame home.png iphone, 1200x630 social card on our brand colors
```

Plain requests work too, such as "put this screenshot in an Android phone". Options cover frame
color, drop shadow, solid or gradient backgrounds, exact output sizes, and PNG, WebP or JPEG.
Portrait and landscape both work. Originals are never modified.

It needs Python 3.9+. On first use it installs [Pillow](https://python-pillow.org) into its own
environment at `~/.cache/device-frame/venv`.

The frames are generic drawings, with no logos or exact model replicas.

## Layout

```
.claude-plugin/marketplace.json            catalog of plugins in this repo
plugins/<plugin>/.claude-plugin/plugin.json
plugins/<plugin>/skills/<skill>/SKILL.md
plugins/<plugin>/skills/<skill>/scripts/   helper scripts, if the skill has any
```
