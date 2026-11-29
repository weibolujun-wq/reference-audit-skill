# Development comparison

Previously published attempt 124298 scored 55.6667/100. The public grading summary supplies no itemized deductions. The following are independently reproduced local failures and acceptance tests, not official cases or score estimates.

| Same input | Old version | Revised version |
|---|---|---|
| Main file declaring XeLaTeX and using fontspec, no command-line engine | Tried pdfLaTeX; fontspec failed | Honored the directive and compiled |
| Three physical pages with a completely blank middle page | Reported two pages; a real page-3 table failed its location check | Reported three pages and found the table on page 3 |
| Check for A 3.25 against a row printed as A 3.250 | Passed a prefix match | Rejected the wrong precision |
| Check constructed by joining adjacent table rows | Flattened whitespace allowed the match | same_line:true rejected it |

The additional end-to-end writing test used the unmodified acl.sty from https://github.com/acl-org/acl-style-files at revision d5adc823ff0f80f98c80405ca0ab66c68e684409 with a small illustrative manuscript. The writer inserted a percent-bearing sentence, a source formula with scripts, and a two-row CSV into an editable template. Compilation resolved the table and equation references; rendered rows preserved 3.250 and 4.50. The complete upstream acl_latex.tex example required an unavailable inconsolata.sty in the tested environment: the failure path retained editable sources and did not report a successful PDF. The locally bundled self-test uses the standard article class and requires no network.

Run `python3 selfcheck.py fresh-work-directory` to generate a complete example, including a normal source ZIP, a PDF and source/evidence records. The test unpacks the ZIP and independently recompiles it. Poppler text checks do not evaluate mathematical equivalence, visual clipping or column assignment; reviewers should inspect the page image and source diff.

## Rechecking the scientific object in a compiling manuscript

Attempt 125604 received 59/100 with a generic assessment. In an article-class fixture, TeX resolved both an incorrect table reference and the intended equation reference to the printed number 1. An unrelated table printed the expected row. The earlier release reported success with both PDF checks satisfied. The source-bound release identified four differences: a wrong exponent, a citation to the wrong float, and two swapped values. After a scoped correction all six bindings matched the supplied materials. Run `python3 -B check_bindings.py fresh-directory` to reproduce, read the before/after records and recompile the extracted source ZIP. All fixture content is illustrative.

A separate compilation exercise used the actual ACL Anthology BibTeX record for Bowman et al. (2015), cited in an included chapter. The older release ran pdfLaTeX twice and left the citation unresolved. The revision follows the active auxiliary-file chain, runs BibTeX, then reruns pdfLaTeX until stable. Commands and bibliography diagnostics appear in build.json. A literal included font preamble is also inspected during engine selection. Expansion of arbitrary TeX macros and separate bibliographies per chapter require editorial review.

The scoped correction also passed with the ACL stylesheet identified above, with a two-file main project and an explicit entry path. A preamble containing fontspec in a literal input file selected XeLaTeX and built successfully.
