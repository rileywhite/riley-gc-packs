{{ define "draft-prs" }}
## Pull requests open as drafts

When you open a pull request, open it as a draft: `gh pr create --draft`.
GitHub runs no checks on a draft, so review fixes pushed to it cost nothing.

Do not mark a pull request ready for review, and do not run `gh pr ready`.
The city's `pr-readiness` order marks a build's pull request ready once the
build has finished, its review has approved it and it merges cleanly.

If the pull request was turned back into a draft, the build's workflow root
records why in `gc.build.pr_draft_reason`. Leave it as a draft.

This changes only how a pull request opens, not when to open one or whether
to.
{{ end }}
