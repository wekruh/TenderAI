### test_real (n=22)

| Metric | base | fewshot | finetuned_v2 |
|---|---:|---:|---:|
| JSON valid | 1.000 | 1.000 | 1.000 |
| Schema valid | 0.136 | 0.182 | 0.818 |
| Type accuracy | 0.364 | 0.409 | 0.682 |
| Scope accuracy | 0.091 | 0.545 | 0.818 |
| Mandatory accuracy | 0.818 | 0.773 | 0.955 |
| Null/condition decision | 0.773 | 0.773 | 0.818 |
| AND/OR structure | 0.591 | 0.500 | 0.682 |
| Field F1 | 0.478 | 0.531 | 0.682 |
| Core condition F1 (field+op+value) | 0.000 | 0.286 | 0.545 |
| Condition precision | 0.000 | 0.071 | 0.217 |
| Condition recall | 0.000 | 0.095 | 0.238 |
| Condition F1 (with qualifiers) | 0.000 | 0.082 | 0.227 |
| Exact match | 0.000 | 0.000 | 0.182 |
| Seconds / example | 1.291 | 1.816 | 1.467 |

### test_synthetic (n=148)

| Metric | base | fewshot | finetuned_v2 |
|---|---:|---:|---:|
| JSON valid | 1.000 | 1.000 | 1.000 |
| Schema valid | 0.351 | 0.385 | 0.939 |
| Type accuracy | 0.507 | 0.655 | 0.946 |
| Scope accuracy | 0.257 | 0.851 | 0.960 |
| Mandatory accuracy | 0.655 | 0.676 | 0.993 |
| Null/condition decision | 0.865 | 0.845 | 1.000 |
| AND/OR structure | 0.737 | 0.716 | 0.946 |
| Field F1 | 0.432 | 0.511 | 0.922 |
| Core condition F1 (field+op+value) | 0.042 | 0.275 | 0.877 |
| Condition precision | 0.000 | 0.127 | 0.723 |
| Condition recall | 0.000 | 0.167 | 0.750 |
| Condition F1 (with qualifiers) | 0.000 | 0.144 | 0.736 |
| Exact match | 0.000 | 0.074 | 0.750 |
| Seconds / example | 1.219 | 1.818 | 1.548 |
