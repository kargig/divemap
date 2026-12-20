#!/bin/bash

# Safe cleanup of local and origin branches that are already on main.
# Squash-merge, rewritten SHAs, and local names like pr-261 are handled
# with tree, ancestry, cherry, and combined patch-id checks.

DRY_RUN=0
if [[ "$1" == "--dry-run" ]]; then
    DRY_RUN=1
    echo "=========================================="
    echo "  DRY RUN MODE: No branches will be deleted"
    echo "=========================================="
fi

echo "Starting safe branch cleanup (Local & Remote)..."

TMPDIR=$(mktemp -d)
PRS_NDJSON="$TMPDIR/merged_prs.ndjson"
GH_ERROR_LOG="$TMPDIR/gh_error.log"
declare -A PR_BY_NUMBER_HEAD
declare -A PR_BY_NUMBER_OID
declare -A PR_BY_NUMBER_MERGE
declare -A PR_BY_HEAD_NUMBER
declare -A WORKTREE_BRANCHES
declare -A FETCHED_PR_HEADS

cleanup() {
    local ref
    while IFS= read -r ref; do
        [[ -n "$ref" ]] && git update-ref -d "$ref"
    done < <(git for-each-ref --format='%(refname)' refs/cleanup)
    rm -rf "$TMPDIR"
}
trap cleanup EXIT

gh_with_backoff() {
    local max_retries=8
    local retry_count=0
    local backoff_time=2
    local output

    while true; do
        output=$("$@" 2>"$GH_ERROR_LOG")
        local exit_code=$?

        if [[ $exit_code -eq 0 ]]; then
            echo "$output"
            return 0
        fi

        if grep -qi "rate limit" "$GH_ERROR_LOG"; then
            if [[ $retry_count -lt $max_retries ]]; then
                echo "⚠️  GitHub API rate limit hit. Retrying in $backoff_time seconds... (Attempt $((retry_count + 1))/$max_retries)" >&2
                sleep $backoff_time
                retry_count=$((retry_count + 1))
                backoff_time=$((backoff_time * 2))
                continue
            else
                echo "❌ GitHub API rate limit exceeded and max retries reached." >&2
                cat "$GH_ERROR_LOG" >&2
                exit 1
            fi
        else
            echo "❌ GitHub API Error:" >&2
            cat "$GH_ERROR_LOG" >&2
            exit 1
        fi
    done
}

load_worktree_branches() {
    local line branch
    while IFS= read -r line; do
        if [[ "$line" == branch\ * ]]; then
            branch=${line#branch refs/heads/}
            WORKTREE_BRANCHES["$branch"]=1
        fi
    done < <(git worktree list --porcelain)
}

load_merged_prs() {
    echo "Fetching merged PRs from GitHub..."
    gh_with_backoff gh api --paginate \
        "repos/{owner}/{repo}/pulls?state=closed&per_page=100" \
        --jq '.[] | select(.merged_at != null) | {number: .number, headRefName: .head.ref, headRefOid: .head.sha, mergeOid: .merge_commit_sha, mergedAt: .merged_at}' \
        > "$PRS_NDJSON"

    local number head oid merge
    # Newest PRs win when a head branch name was reused.
    while IFS=$'\t' read -r number head oid merge; do
        [[ -z "$number" ]] && continue
        PR_BY_NUMBER_HEAD["$number"]=$head
        PR_BY_NUMBER_OID["$number"]=$oid
        PR_BY_NUMBER_MERGE["$number"]=$merge
        if [[ -z "${PR_BY_HEAD_NUMBER[$head]:-}" ]]; then
            PR_BY_HEAD_NUMBER["$head"]=$number
        fi
    done < <(jq -r 'select(.number != null) | [.number, .headRefName, .headRefOid, .mergeOid] | @tsv' "$PRS_NDJSON" | sort -t $'\t' -k1,1nr)

    echo "Loaded $(jq -s 'length' "$PRS_NDJSON") merged PRs."
}

resolve_pr_number() {
    local branch=$1
    if [[ -n "${PR_BY_HEAD_NUMBER[$branch]:-}" ]]; then
        echo "${PR_BY_HEAD_NUMBER[$branch]}"
        return 0
    fi
    if [[ "$branch" =~ ^pr-([0-9]+)([_-].*)?$ ]]; then
        local number=${BASH_REMATCH[1]}
        if [[ -n "${PR_BY_NUMBER_HEAD[$number]:-}" ]]; then
            echo "$number"
            return 0
        fi
    fi
    return 1
}

fetch_pr_head() {
    local number=$1
    if [[ -n "${FETCHED_PR_HEADS[$number]:-}" ]]; then
        return 0
    fi
    if git fetch origin "refs/pull/${number}/head:refs/cleanup/pr-${number}" >/dev/null 2>&1; then
        FETCHED_PR_HEADS["$number"]=1
        return 0
    fi
    return 1
}

find_squash_commit() {
    local base=$1
    local number=$2
    local merge_oid=${PR_BY_NUMBER_MERGE[$number]:-}
    local commit subject

    if [[ -n "$merge_oid" ]] && git cat-file -e "${merge_oid}^{commit}" 2>/dev/null; then
        if git merge-base --is-ancestor "$merge_oid" "$base"; then
            echo "$merge_oid"
            return 0
        fi
    fi

    while IFS= read -r commit; do
        subject=$(git log -1 --format='%s' "$commit")
        if [[ "$subject" == *"(#${number})" ]]; then
            echo "$commit"
            return 0
        fi
    done < <(git log "$base" --format='%H' --grep "(#${number})")

    return 1
}

patch_id_for_range() {
    local from=$1
    local to=$2
    git diff "$from" "$to" | git patch-id --stable | awk '{print $1}'
}

patch_id_for_commit() {
    local commit=$1
    git show "$commit" -p --format= | git patch-id --stable | awk '{print $1}'
}

cherry_all_equivalent() {
    local base=$1
    local tip=$2
    local cherry plus
    cherry=$(git cherry "$base" "$tip")
    [[ -z "$cherry" ]] && return 1
    plus=$(printf '%s\n' "$cherry" | grep -c '^+')
    [[ "$plus" -eq 0 ]]
}

# Sets CLASSIFY_SAFE and CLASSIFY_REASON.
classify_tip() {
    local tip=$1
    local base=$2
    local branch=$3
    local pr_number=""
    local pr_head_oid=""
    local squash=""
    local merge_base=""
    local branch_patch=""
    local squash_patch=""
    local parent_count=0

    CLASSIFY_SAFE=0
    CLASSIFY_REASON="Contains unmerged work"

    if git merge-base --is-ancestor "$tip" "$base"; then
        CLASSIFY_SAFE=1
        CLASSIFY_REASON="fully merged into ${base}"
        return 0
    fi

    if cherry_all_equivalent "$base" "$tip"; then
        CLASSIFY_SAFE=1
        CLASSIFY_REASON="every unique commit already has an equivalent patch on ${base}"
        return 0
    fi

    if [[ ${HAS_GH:-0} -eq 1 ]]; then
        pr_number=$(resolve_pr_number "$branch" || true)
    fi

    if [[ -z "$pr_number" ]]; then
        CLASSIFY_REASON="no merged PR found for this branch name"
        return 1
    fi

    pr_head_oid=${PR_BY_NUMBER_OID[$pr_number]}
    if [[ "$tip" == "$pr_head_oid" ]]; then
        CLASSIFY_SAFE=1
        CLASSIFY_REASON="PR #${pr_number} merged; tip matches PR head SHA"
        return 0
    fi

    squash=$(find_squash_commit "$base" "$pr_number" || true)
    if [[ -n "$squash" ]]; then
        parent_count=$(git rev-list --parents -n 1 "$squash" | awk '{print NF-1}')
        if [[ "$parent_count" -eq 1 ]]; then
            merge_base=$(git merge-base "$base" "$tip")
            branch_patch=$(patch_id_for_range "$merge_base" "$tip")
            squash_patch=$(patch_id_for_commit "$squash")
            if [[ -n "$branch_patch" && "$branch_patch" == "$squash_patch" ]]; then
                CLASSIFY_SAFE=1
                CLASSIFY_REASON="PR #${pr_number} squash-merged; combined patch matches ${squash:0:8}"
                return 0
            fi
        fi
    fi

    if fetch_pr_head "$pr_number"; then
        local fetched_head fetched_tree tip_tree
        fetched_head=$(git rev-parse "refs/cleanup/pr-${pr_number}")
        fetched_tree=$(git rev-parse "refs/cleanup/pr-${pr_number}^{tree}")
        tip_tree=$(git rev-parse "${tip}^{tree}")

        if [[ "$tip" == "$fetched_head" ]]; then
            CLASSIFY_SAFE=1
            CLASSIFY_REASON="PR #${pr_number} merged; tip matches fetched PR head"
            return 0
        fi
        if [[ "$tip_tree" == "$fetched_tree" ]]; then
            CLASSIFY_SAFE=1
            CLASSIFY_REASON="PR #${pr_number} merged; tip tree matches PR head tree"
            return 0
        fi
        if git merge-base --is-ancestor "$tip" "$fetched_head"; then
            CLASSIFY_SAFE=1
            CLASSIFY_REASON="PR #${pr_number} merged; local tip is behind the merged PR head"
            return 0
        fi
    fi

    CLASSIFY_REASON="PR #${pr_number} merged, but this tip has unique work or a different snapshot"
    return 1
}

delete_remote_branch() {
    local branch=$1
    local reason=$2
    if [[ $DRY_RUN -eq 1 ]]; then
        echo "[DRY RUN] Would delete remote branch: origin/${branch} (${reason})"
    else
        echo "✅ Deleting remote branch: origin/${branch} (${reason})"
        git push origin --delete "$branch" >/dev/null 2>&1
    fi
}

delete_local_branch() {
    local branch=$1
    local reason=$2
    if [[ $DRY_RUN -eq 1 ]]; then
        echo "[DRY RUN] Would delete local branch: ${branch} (${reason})"
    else
        git branch -D "$branch" >/dev/null 2>&1
        echo "✅ Deleted local branch: ${branch} (${reason})"
    fi
}

if ! command -v gh &> /dev/null; then
    echo "Warning: GitHub CLI (gh) is not installed. Squash-merged branches will use patch checks only."
    HAS_GH=0
elif ! command -v jq &> /dev/null; then
    echo "Warning: jq is not installed. Squash-merged branches will use patch checks only."
    HAS_GH=0
else
    HAS_GH=1
    load_merged_prs
fi

load_worktree_branches

echo "Fetching origin..."
git fetch origin >/dev/null 2>&1

echo ""
echo "--- Cleaning up REMOTE branches ---"
while IFS= read -r branch; do
    [[ "$branch" == "main" || "$branch" == "HEAD" ]] && continue
    remote_tip=$(git rev-parse "origin/${branch}")
    classify_tip "$remote_tip" "origin/main" "$branch" || true
    if [[ $CLASSIFY_SAFE -eq 1 ]]; then
        delete_remote_branch "$branch" "$CLASSIFY_REASON"
    fi
done < <(git for-each-ref --format='%(refname:strip=3)' refs/remotes/origin)

echo ""
echo "--- Pruning remote-tracking branches ---"
if [[ $DRY_RUN -eq 1 ]]; then
    echo "[DRY RUN] Would prune stale remote-tracking branches"
else
    git fetch --prune >/dev/null 2>&1
    echo "✅ Pruned stale remote-tracking branches"
fi

echo ""
echo "--- Cleaning up LOCAL branches ---"
current_branch=$(git branch --show-current)

while IFS= read -r branch; do
    [[ "$branch" == "main" ]] && continue

    if [[ "$branch" == "$current_branch" ]]; then
        echo "⏭️  Skipped local branch: $branch (currently checked out)"
        continue
    fi

    if [[ -n "${WORKTREE_BRANCHES[$branch]:-}" ]]; then
        echo "⏭️  Skipped local branch: $branch (checked out in another worktree)"
        continue
    fi

    local_tip=$(git rev-parse "$branch")
    classify_tip "$local_tip" "main" "$branch" || true
    if [[ $CLASSIFY_SAFE -eq 1 ]]; then
        delete_local_branch "$branch" "$CLASSIFY_REASON"
    else
        echo "⏭️  Skipped local branch: $branch (${CLASSIFY_REASON})"
    fi
done < <(git for-each-ref --format='%(refname:short)' refs/heads)

echo ""
echo "Cleanup complete!"
