# Stage 3 direct capacity probe

## Method

Thirty previously examined V10 holdout questions were paired with their
Stage 1 PDF-verified quotes. The local Qwen2-family base was loaded from
revision aa8e72537993ba99e69dfaafa59ed015b17504d1 in NF4, without an adapter.
Only the question and quote were supplied. Greedy decoding, max 128 new
tokens, no retrieval, passage selection, or output validation. Document text
was treated as untrusted evidence. Outputs and telemetry remain local under
LOCALAPPDATA/TenderAI-stage3-capacity.

## Provisional results

| Condition | Full | Partial | Wrong | Abstain |
| --- | ---: | ---: | ---: | ---: |
| Stage 1 C (filtered, oracle quote) | 17 | 2 | 0 | 11 |
| Direct base (oracle quote) | 23 | 2 | 0 | 5 |

Direct full accuracy 76.7%, provisional manual comparison with questions
and supplied quotes. Partial IDs 12 and 17 omit additional conditions.
Abstentions 02, 04, 08, 13 and 20 reflect insufficient specificity or
incomplete evidence. Of the 11 Stage 1 C abstentions, eight were fully
answered and three remained abstentions. Grading is not human approved.
No wrong answer in this small sample does not establish a zero error rate.

The oracle quote is a substantial advantage. This does not measure
end-to-end accuracy or establish a ceiling for unseen documents. Different
prompts and missing surrounding context confound comparisons with C+.
No model training was performed.

## Safety and reproducibility

The monitored run exited 0 with 30 outputs. Peak GPU 58 C, RAM 60.9%,
VRAM 3430 MiB, minimum disk 100046876672 bytes. Monitor stopped on GPU
>=85 C, RAM >=90%, disk below its configured reserve or unavailable telemetry.
The monitor may impose a stricter disk reserve than 30 GB.

From PowerShell, using the existing local environment and a fresh output directory

~~~powershell
$work = Join-Path $env:LOCALAPPDATA 'TenderAI-stage3-capacity'
& "$env:LOCALAPPDATA/TenderAI-v5/venv/Scripts/python.exe" scripts/stage3_capacity.py launch --work $work --base "$env:LOCALAPPDATA/TenderAI-v8/sharded/aa8e72537993ba99e69dfaafa59ed015b17504d1"
python -m unittest discover -s tests -p test_stage3_capacity.py
~~~

Two prompt tests passed. Existing output is opened exclusively to avoid
overwriting prior evidence.

## Grading recheck

See the [independent provisional grading recheck](STAGE3-OPTIONS.md#independent-provisional-grading-recheck) for ambiguities and possible changes to the reported tally.
