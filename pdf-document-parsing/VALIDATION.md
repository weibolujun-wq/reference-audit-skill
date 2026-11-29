# Published-paper comparison

Development check on the 16-page ACL version of Devlin et al., BERT, https://aclanthology.org/N19-1423/ . Input PDF SHA-256: 987545ffb087f1ece898142c403a516baeabeb70ce19089397fac6f7db12c3d4. Both parser versions processed the same document. The checks below were selected during development and are not held-out contest cases.

Expected appendix nodes A, A.1–A.5, B, B.1, C, C.1–C.2: 0/11 in submission 118547; 11/11 after the section parser change. B.1 spans two title lines and ends with “Benchmark Experiments.” The evidence index now retains the marker line and both title lines. On physical page 1 the search phrases “new language representation model”, “can be fine-tuned”, and “unlabeled text by jointly conditioning” returned hits for 1/3 before and 3/3 after. Raw transcriptions remain available for checking uncertain hyphenation. Use lookup.py with find and --page 1 to repeat.
