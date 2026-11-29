# Methods and experiments writer

Start with SKILL.md. The agent interprets the actual research materials, identifies run and phase, writes sentences and reviews their scientific meaning. The standard-library compiler fills those sentences from located source observations and exports editable Markdown, a parameter CSV and a JSON audit. Use Python 3.9 or later. The example analysis optionally uses scikit-learn 1.8.0.

Run `python3 draft.py example/plan.json demo` from this directory. The exact numeric seed and accuracy values for two distinct objects can be inspected in demo/parameters.csv. The example illustrates one split, one baseline and one decision tree. It does not estimate variability or demonstrate general model superiority.

With heterogeneous material, record the original path, page, table, run and software version when preparing UTF-8 snapshots. Exact quotation and JSON-pointer matching do not independently establish authorship, causal support, statistical comparability or correctness of a manually supplied source scope.

The local design trial used the same model and packet for a plain prompt and a run-scoped writing prompt. The plain response transferred seed 42 from R18 to R17; the guided response identified R17's seed as missing. This is one illustrative trial. Platform comparison across its fixed cases is independent.
