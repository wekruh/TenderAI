# A/B/C grounded QA comparison

The isolated B method generates exact source quotations with page citations. It rejects malformed output, missing source spans, incomplete sentences and weak question anchors. These checks cannot guarantee that a quotation answers the question. C preserves an accepted A answer and otherwise uses an accepted B quotation.

The monitored comparison used the same 50 questions and retrieval inputs. The A run reproduced the earlier answers and retrieval pages. Source grading used the frozen references with strict coverage of their stated conditions. No human approval is implied.

| Method | Complete | Partial | Wrong | Abstained |
| --- | ---: | ---: | ---: | ---: |
| A | 35 | 5 | 1 | 9 |
| B | 5 | 2 | 1 | 42 |
| C | 38 | 5 | 1 | 6 |

| Output | SHA-256 |
| --- | --- |
| A | `a9562aa6faecf9317b90aa342707f00894601f397e25914c49d3cdb19aeca8d6` |
| B | `edac695da4572044434c37f5372253662652cbb253e3be017249bcf062792525` |
| C | `db0ee3d068798beee65a543c9c62ef9244fecf6055ff37f1ab0c6c459ff1b9ec` |

B completed blind-02, blind-06, blind-07, blind-08 and blind-16. Its partial results were blind-09 and blind-19. Its wrong result was fresh-09, where the quotation concerned a different responsible party. C recovered blind-06, blind-07 and blind-16 from A's abstentions. Remaining C grades follow A.

The earlier questions informed development. The blind questions provide a limited check over previously indexed procedures. These results do not establish performance on unseen procedures.
