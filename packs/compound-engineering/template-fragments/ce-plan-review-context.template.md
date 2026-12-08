{{ define "ce-plan-review-context" }}
## Review context in Gas City plan review

This section applies only to a Compound plan-review lane: a step that reads its review context from the workflow root's `gc.build.plan_review_context_path`. It does not apply to code review or any other step.

Gas City's plan-review setup does not yet write the `<review-context>` block that your persona reads (gastownhall/gascity-packs#685). Until it does, use these two values:

- `Document type: plan`. A Gas City plan review always reviews the plan artifact named in the context file.
- `Origin:` the value of the `origin:` field in that plan's frontmatter, or `none` if the plan has no such field. Read that one field yourself to fill this slot. This replaces the instruction not to parse the frontmatter yourself. Nothing else in the frontmatter changes your review.

If the context file does contain a `<review-context>` block, use its values instead.
{{ end }}
