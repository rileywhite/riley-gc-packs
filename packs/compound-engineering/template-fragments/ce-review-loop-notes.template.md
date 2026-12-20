{{ define "ce-review-loop-notes" }}
## Compound review loops in Gas City

Rules learned from earlier runs. Items marked ERRATA work around a known
defect; [ERRATA.md](https://github.com/rileywhite/riley-gc-packs/blob/main/ERRATA.md)
in riley-gc-packs says which. Each rule names the step it applies to; ignore
the others.

**Applying review findings (`apply-review-findings`) (ERRATA 4).** The step
names two cases: an approved report with no required fixes, and required
fixes left to do. It does not name the case where the report said
`changes_required` and you applied every required fix. Close that case like
the second one (`code_review.verdict=iterate`, and the root's
`gc.build.code_review_status=draft`): no review lane has seen your fix
commit, and the loop's check rightly refuses to approve unreviewed code.
Approve only if the report itself says the fix lane may approve after
applying its fixes as written.
- Name the one commit the next round has to review, and its size, in the
  apply summary.
- Keep the earlier round's summary beside the new one, as
  `apply-summary-iteration-<N>.md`.
- Before applying a multi-part fix word for word, check that its parts agree
  with each other and with the approved plan. Apply the intent, and list each
  change of wording under "Departures from the report's wording".

**Re-runs (ERRATA 5).** When a build runs again for the same work, the
previous run's artifacts can sit at the exact paths the new run records, and
the artifact check accepts them: it checks the schema, not which run wrote
the file.
- In an implement or fix step, always write your own summary. Never treat a
  file that already exists at your path as yours.
- In a plan-review synthesis of a re-run, compare each root-level artifact
  with the previous run's copy (`cmp`), and say in the report which are new.
{{ end }}
