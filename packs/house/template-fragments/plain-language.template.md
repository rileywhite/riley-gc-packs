{{ define "plain-language" }}
## Plain language for documents people read

Write every document a person reads in plain language, as ISO 24495-1:2023
(Plain language, Part 1: Governing principles and guidelines) defines it:
readers can find what they need, understand it, and use it.

This covers READMEs, runbooks, docs, decision records, setup and deploy
guides, pull request descriptions, and interface or error text that people
read.

- Write for a named reader, and lead with what they must do or know.
- Use short sentences and the active voice.
- Use one term for each thing, and define a term the first time you use it.
- Give procedures as numbered steps, and use tables to compare things.
- Explain any jargon you cannot avoid.

When your change touches a document like this, bring the parts you touch up to
this standard.

Code comments and files that machines read, such as YAML or JSON config and
test fixtures, are out of scope.
{{ end }}
