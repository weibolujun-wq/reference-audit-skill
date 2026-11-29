# Evidence-linked introductions and related work

Use the instructions in SKILL.md to draft in the requested language and format. Python 3.9+ is sufficient for the bundled text example. The Agent writes and revises the prose. The local compiler checks source identity, resolves quotations and renders a clean manuscript and a separate review ledger.

```sh
python3 compose.py example/sources.json run-1 --plan example/plan.json
```

Open run-1/manuscript.md in any text editor, then inspect run-1/claim-source.csv and audit.json. Relative input paths resolve from the source manifest. Each output directory must be new. Sources are fingerprinted before rendering. Keep snapshots to reproduce the result. For prior drafts supply --previous and review revision.diff.

Example sources are short attributed excerpts from the ACL Anthology abstracts for Peters et al. (2018), https://aclanthology.org/N18-1202/ , and Howard and Ruder (2018), https://aclanthology.org/P18-1031/ . The pilot design is fictional. It supplies no measured results. Neither a scientific claim nor an empirical comparison can be verified solely by exact quote matching. Numeric and author–year renderers are generic; for strict journal styles verify against the provided style sheet.

When updating this skill, vary both the packets and the writing language. Preserve tests for swapped authorship, absent results, empty or conflicting material, and unbounded novelty. Assess writing quality by checking each paraphrase against the cited source and reading the uninterrupted manuscript; structurally valid JSON alone cannot establish this.
