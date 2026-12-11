### test_real (n=4; preliminary, draft labels)

The contaminated EuroHPC turnover example is excluded from scoring. Its raw prediction rows remain in the base and fine-tuned files marked `excluded: true`; aggregation uses the four remaining examples.

| Metric | base | finetuned | Δ |
|---|---:|---:|---:|
| JSON valid | 1.000 | 1.000 | +0.000 |
| Schema valid | 0.250 | 1.000 | +0.750 |
| Type accuracy | 0.750 | 1.000 | +0.250 |
| Scope accuracy | 0.000 | 1.000 | +1.000 |
| Mandatory accuracy | 1.000 | 1.000 | +0.000 |
| Null/condition decision | 1.000 | 1.000 | +0.000 |
| AND/OR structure | 1.000 | 1.000 | +0.000 |
| Field F1 | 0.600 | 1.000 | +0.400 |
| Core condition F1 (field+op+value) | 0.000 | 0.600 | +0.600 |
| Condition precision | 0.000 | 0.200 | +0.200 |
| Condition recall | 0.000 | 0.200 | +0.200 |
| Condition F1 (with qualifiers) | 0.000 | 0.200 | +0.200 |
| Exact match | 0.000 | 0.250 | +0.250 |
| Seconds / example | 2.000 | 2.682 | +0.682 |

### test_synthetic (n=148; preliminary; v2 is tuned-on-test)

| Metric | base | finetuned | Δ |
|---|---:|---:|---:|
| JSON valid | 1.000 | 1.000 | +0.000 |
| Schema valid | 0.351 | 0.966 | +0.615 |
| Type accuracy | 0.507 | 0.932 | +0.426 |
| Scope accuracy | 0.257 | 0.946 | +0.689 |
| Mandatory accuracy | 0.655 | 0.872 | +0.216 |
| Null/condition decision | 0.865 | 0.953 | +0.088 |
| AND/OR structure | 0.737 | 0.885 | +0.149 |
| Field F1 | 0.432 | 0.917 | +0.485 |
| Core condition F1 (field+op+value) | 0.042 | 0.838 | +0.796 |
| Condition precision | 0.000 | 0.655 | +0.655 |
| Condition recall | 0.000 | 0.720 | +0.720 |
| Condition F1 (with qualifiers) | 0.000 | 0.686 | +0.686 |
| Exact match | 0.000 | 0.608 | +0.608 |
| Seconds / example | 1.156 | 1.460 | +0.304 |
