# Reference Audit

An offline, agent-operated editor for claim-level citations. Python 3.9+ and Pandoc 3.1+ with citeproc. Start with [the workflow](SKILL.md). Use separate input, working and output directories. No package installation or service credential is needed when these tools are available. The optional Crossref check requires internet access.

```sh
python3 manuscript.py example/whole.md example/three-records.json example-output --style gb --decisions example/whole-review.json --preview
python3 -B selfcheck.py --published
```

The full example generates an editable manuscript, source crosswalk, per-occurrence CSV, change diff and an uncertainty label for the unresolved legacy number. With LibreOffice installed, --preview also renders the DOCX to PDF. The example input contains three real ACL records and an illustrative draft. Reproducible checks and limits are in [VALIDATION.md](VALIDATION.md).

The separate minimal insertion example intentionally leaves the figure attribution open. Its source paragraph is a short quotation from the abstract of Peters et al. (2018), *Deep Contextualized Word Representations*, ACL Anthology N18-1202. The editable manuscript is illustrative. Bibliographic metadata comes from the ACL Anthology BibTeX export. Example outputs are described in SKILL.md.

The styles were obtained from the Citation Style Language styles repository at https://github.com/citation-style-language/styles . The two unmodified styles include their original attribution and Creative Commons license declarations. APA is the seventh edition. The numeric Chinese style implements GB/T 7714—2015. Additional independent CSL styles can be supplied by path.

A reviewer should check version identity, the statement supported, and the local insertion point. A stable DOI, registry match, and successful rendering establish different properties. The optional source search returns candidates and each assessed claim needs a rationale and exact quotation. Native tracked changes, Zotero/EndNote Word field codes, and field-preserving round trips are outside the command-line Markdown renderer.
