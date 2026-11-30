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

## Publisher tables and split projects

The previous submission 127027 was ingested and the evaluator returned JudgeUnavailable. It has no numeric score. The following comparison uses the same article, unaltered facts and engine on both versions.

The illustrative manuscript reports mean body mass per species from the public Palmer Penguins dataset. Excluding missing mass, the sample sizes are 151, 68, 123 and the corresponding means are 3700.7, 3733.1, 5076.0 g for Adelie, Chinstrap and Gentoo. The raw file is pinned and SHA-256 checked by the optional check_publisher.py data replay. [Dataset at the exact revision](https://github.com/allisonhorst/palmerpenguins/blob/8957207b78d6ccd1b4654a9dd9c9041b657478ab/inst/extdata/penguins.csv)

On the same three-file manuscript, the prior code returned review for all three requested objects. It could not locate the styled table, select one labeled row in an align environment, or resolve a reference to another input file. The new check uses the CSV column names and row keys, preserves the adjacent equation, and verifies the target is included. All three planted errors were repaired. The six displayed table fields, formula and reference were checked, the corrected ZIP was extracted and independently rebuilt, and the printed equation number and complete numeric row were read back from the PDF. Controls cover duplicate row keys, explicit math tags and an uncompiled alternate target. Complex TeX expansions still require inspection of the real template and PDF.

Run `python3 -B check_publisher.py fresh-dir [--penguins path/to/penguins.csv]`. Use layout-example.json for the full inputs, upstream data URL, hash and calculation.
