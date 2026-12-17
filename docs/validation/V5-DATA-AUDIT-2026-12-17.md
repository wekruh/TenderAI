# V5 data audit

The unchanged V4 synthetic corpus contains 2,010 training, 46 validation and
46 test examples. All user excerpts are unique within each split and have zero
exact overlap across splits. Recorded template IDs have zero pairwise overlap.
This does not establish procedure independence. 1,046 training examples and all
validation and test examples lack procedure IDs.

| Split | SHA-256 |
|---|---|
| train | cde64158f5c1a80ae62b62273dbd18e780a4f8a9f7181c9f26a6f364155d90fc |
| valid | 0dd95305fe57fccdc5880ad00a3feab94bf18e9afca3dae805601db91e3e68e3 |
| test_synthetic | 4a586cb8defbba209f5dbabe1c17b62382d02da88a77b1458c1874db8c96c941 |

V3 retained historical training examples and separated new template variants
by split. V4 added training-only synthetic procedures. The real development
set contains 22 reviewed excerpts and was previously used for error analysis.
It is not an independent final test. No labels were changed.

The nine public PDFs in SOURCE_DOCUMENTS.json were recovered locally and
verified against their pinned hashes. They remain excluded from Git.
`python scripts/check_real_extraction_sources.py` checked seven source PDFs
and matched 19 of 22 excerpts by strict normalized substring. The three
unmatched cases were eacea_senior, ec_lang_b2 and ec_lang_c1, previously
documented formatting differences. `python scripts/validate_eval.py --strict`
reported 30 cases and 22 evidence quotes found. The source check remains
nonzero due to those three mismatches. Commands used PYTHONUTF8=1.
