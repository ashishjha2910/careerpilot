---
title: Git
summary: Version control for code and infrastructure — commits, branches, merging and rebasing, pull requests, undoing mistakes safely and keeping secrets out of history.
minutes: 60
match: Git
---

## Why it matters

Every engineering team keeps code, configuration and infrastructure-as-code in Git, and reviews changes through pull requests. Using Git confidently — and recovering calmly from mistakes — is a baseline expectation in any infrastructure or DevOps interview.

## The mental model

```text
 Working directory  --git add-->  Staging area (index)  --git commit-->  Local repository  --git push-->  Remote (GitHub)
        ^                                                                        |
        +---------------------------- git restore / checkout ---------------------+
                                                     <--git pull / fetch + merge--
```

- A **commit** is a snapshot of the whole project plus a message, an author and a pointer to its parent commit(s). Its ID is a hash such as `3f9a1c2`.
- A **branch** is just a movable pointer to a commit. `main` is the default branch.
- `HEAD` points to the branch (or commit) you're currently on.
- A **remote** (usually `origin`) is another copy of the repository, for example on GitHub.

## Daily commands

```bash
git status                       # what changed?
git diff                         # unstaged changes;  git diff --staged  for staged ones
git add file.py                  # stage a file (git add -p to stage parts of files)
git commit -m "Add DNS audit retry with backoff"
git log --oneline --graph -15    # history
git switch -c fix/dns-timeout    # create and move to a new branch
git push -u origin fix/dns-timeout
git pull --rebase                # update from the remote, replaying your commits on top
```

Good commit messages say *what and why* in the imperative: "Fix timeout when resolver is slow", not "changes" or "final final 2".

## Branching and pull requests

The common team workflow (GitHub flow):

1. Branch from an up-to-date `main`.
2. Make small, focused commits.
3. Push and open a **pull request (PR)**: a description, a link to the ticket, and evidence it works.
4. Automated checks (CI) run; teammates review.
5. Merge into `main` (often with **squash merge**), delete the branch.

**Merge vs rebase**

```text
 Merge:  keeps both histories and adds a merge commit         Rebase: replays your commits on top of main (linear history)
   main:  A---B---C-------M                                     main:  A---B---C
                \        /                                                     \
   feature:      D---E--'                                       feature:        D'---E'
```

Rule: **never rebase commits that others have already pulled** (shared branches). Rebasing your own unpushed or personal feature branch is fine.

**Merge conflicts** happen when two branches change the same lines. Git marks them:

```text
<<<<<<< HEAD
timeout = 5
=======
timeout = 10
>>>>>>> feature/longer-timeout
```

Edit the file to the correct result, remove the markers, `git add` it, then `git commit` (or `git rebase --continue`).

## Undoing things safely

| Situation | Command |
| --- | --- |
| Discard unstaged changes to a file | `git restore file.py` |
| Unstage a file | `git restore --staged file.py` |
| Fix the last commit's message or add a forgotten file (not yet pushed) | `git commit --amend` |
| Undo a pushed commit safely (creates a new "reverse" commit) | `git revert <commit>` |
| Move the branch back, keeping changes in the working tree | `git reset --soft HEAD~1` |
| Throw away commits and changes (destructive) | `git reset --hard <commit>` |
| "I lost a commit" | `git reflog` shows where HEAD has been; recover with `git switch -c rescue <hash>` |
| Put work aside temporarily | `git stash` / `git stash pop` |

On shared branches prefer `revert` over `reset` + force-push. If you must force-push your own branch, use `git push --force-with-lease`, which refuses if someone else pushed in the meantime.

## Secrets and history

Git remembers everything. A key committed once stays in history even after you delete the file in a later commit, and public repos are scanned by bots within minutes. If a secret is ever committed: **revoke/rotate it first**, then clean history (`git filter-repo`) and force-push, and turn on secret scanning and push protection. Prevent it with `.gitignore` (`.env`, `*.pem`, `.edgerc`), `.env.example` files, and pre-commit scanners such as gitleaks.

## Commands to try

```bash
mkdir -p ~/git-lab && cd ~/git-lab && git init -b main
git config user.name "Your Name"; git config user.email "you@users.noreply.github.com"
echo "timeout = 5" > app.conf && git add . && git commit -m "Add config"

git switch -c feature/longer-timeout
echo "timeout = 10" > app.conf && git commit -am "Raise timeout to 10s"
git switch main
echo "timeout = 7" > app.conf && git commit -am "Raise timeout to 7s"
git merge feature/longer-timeout          # CONFLICT: resolve it
cat app.conf                              # edit to the right value, remove markers
git add app.conf && git commit -m "Merge longer timeout"
git log --oneline --graph --all

git reset --hard HEAD~1 && git reflog | head -5   # "lose" the merge, then find it in the reflog
```

## Common mistakes

- Committing `.env`, keys, large binaries or `node_modules`.
- Force-pushing to `main` or a shared branch.
- Huge PRs mixing unrelated changes — reviewers can't review them properly.
- Working for days without pulling, then facing giant conflicts.

## Self-check quiz

**Q1. What's the difference between `git fetch` and `git pull`?**

> **Answer:** `fetch` downloads new commits from the remote without changing your branch; `pull` fetches and then merges (or rebases) them into your current branch.

**Q2. You pushed a bad commit to `main`. How do you undo it safely?**

> **Answer:** `git revert <commit>` and push. It adds a new commit that reverses the change without rewriting shared history.

**Q3. When should you not use `git rebase`?**

> **Answer:** On commits that other people have already pulled, such as a shared branch, because rewriting them forces everyone else to reconcile diverged history.

**Q4. You deleted a file containing an API key in a new commit. Is the key safe?**

> **Answer:** No. It's still in the earlier commit in history. Rotate the key immediately, then clean the history and force-push.

**Q5. What does `git reflog` help with?**

> **Answer:** It records where HEAD and branches pointed recently, so you can find and recover commits "lost" after a reset, rebase or branch deletion.

## Interview questions

**Explain the difference between merge and rebase.**

> **Answer:** Merge combines two branches by creating a merge commit, preserving the exact history of both. Rebase moves your commits so they sit on top of another branch, rewriting them into a linear history. Rebase gives cleaner history for personal branches; merge is safer for shared branches because it doesn't rewrite commits others depend on.

**Describe your team workflow for making a change.**

> **Answer:** Pull the latest main, create a feature branch, make small commits with clear messages, push, and open a pull request describing the change and how it was tested. CI runs tests and linters, a teammate reviews, I address comments, then it's squash-merged and the branch is deleted. For infrastructure, the PR also shows the plan or diff of what will change.

**How do you resolve a merge conflict?**

> **Answer:** Run `git status` to see the conflicted files, open each one, decide the correct combined content between the markers (talking to the other author if unsure), remove the markers, test, `git add` the files and finish with `git commit` or `git rebase --continue`.

**What would you do if you accidentally pushed a secret?**

> **Answer:** Treat it as compromised: revoke or rotate it immediately, check logs for misuse, then remove it from history with `git filter-repo` (or BFG) and force-push, ask collaborators to re-clone, and add prevention — `.gitignore`, secret scanning, push protection and pre-commit hooks.
