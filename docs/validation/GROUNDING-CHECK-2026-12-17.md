# Grounded answer safety check

The local base model was run on five public evaluation cases (D02, D05,
D06, D08, I01). The original outputs are in
`results/local_grounding_check/e2e.json`. Generation uses the base model
with the adapter disabled, as in the application answer path.

Three answers (D05, D06, D08) were bare numbers and were previously accepted
despite omitting or misstating the requested conditions. The support check now
rejects bare numeric answers. Currency amounts must also match a currency and
amount pair on a cited page. The UI suppresses unsupported answers.

An offline replay of the recorded answers against the stored page text rejected
all five answers. This checks the guard only and does not rerun generation.
A rejection is not proof that every remaining answer is correct. The guard
can also reject a correct bare number. Human review of meaning, conditions and
source context remains necessary.

Regression command: `./.venv/bin/python -m unittest discover -s tests`.
