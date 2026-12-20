---
name: branch-management
description: Guidelines and automated scripts for managing, naming, and safely cleaning up Git branches (both local and remote) in the divemap project. Use when asked to manage branches, clean up merged branches, or understand branch conventions.
---

# Branch Management

This skill provides guidelines and automated tools for managing Git branches in the Divemap project. It ensures that branches follow the correct naming conventions and provides a robust, safe method for cleaning up stale branches that have been merged.

## Branching Conventions

When working in the Divemap project, always adhere to the following conventions:
- **Feature Branches:** ALWAYS create a feature branch for changes: `feature/[task-name-kebab-case]`.
- **Bug Fixes:** Use `fix/[issue-description-kebab-case]`.
- **No Direct Commits:** NEVER work directly on `main` or `master`. 

## Branch Cleanup

Over time, local and remote branches accumulate. Cleaning them up can be tricky because GitHub "Squash and Merge" operations change the commit hash, which makes `git branch -d` fail locally since Git cannot find the original commit in the `main` branch's history.

To solve this problem safely without losing data, this skill bundles a sophisticated cleanup script.

### The Cleanup Strategy
The bundled cleanup script (`scripts/cleanup_branches.sh`) performs a multi-stage validation before deleting any branch:

1. **Merged PR lookup:** It loads every merged PR, not a fixed recent window. Branch names can match the PR head, or local names like `pr-261`.
2. **Safe-delete checks:** A tip is deleted only when at least one of these is true:
   - It is an ancestor of `main`.
   - Every unique commit already has an equivalent patch on `main` (`git cherry`).
   - The tip SHA matches the merged PR head.
   - The combined branch patch matches the squash commit on `main`.
   - The tip tree matches the merged PR head tree, even if SHAs were rewritten.
   - The tip is an ancestor of the merged PR head, so the local branch is only behind.
3. **Worktrees:** Branches checked out in another worktree are skipped.
4. **Resiliency:** GitHub API calls retry with exponential backoff on rate limits.

### Running the Cleanup Script

To execute a safe cleanup of both local and remote branches:

```bash
# To perform a dry run (shows what would be deleted without making any changes)
bash .gemini/skills/branch-management/scripts/cleanup_branches.sh --dry-run

# To perform the actual cleanup
bash .gemini/skills/branch-management/scripts/cleanup_branches.sh
```

**Note:** The script relies on the GitHub CLI (`gh`). Ensure `gh` is installed and authenticated for squash-merge detection to function properly.
