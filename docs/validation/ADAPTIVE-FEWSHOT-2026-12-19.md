# Adaptive few-shot F experiment

The frozen adaptive F experiment failed the prespecified criteria. Keep the
existing F baseline. No model weights or application defaults changed.

## Method

For each of the 68 development inputs, a cached MiniLM encoder ranked the 2010
synthetic V4 training excerpts on CPU. The selector used only query text, with
stable cosine ranking and two demonstrations. It excluded exact matches,
near matches with at least eight shared five-word shingles and 80% containment,
and repeated templates or near-duplicate demonstrations. Selection was frozen
before model evaluation. No evaluation targets entered selection. The model
used the same pinned V5 adapter, NF4/FP16, greedy decoding, identification pass
and schema-constrained F extraction. Only the two training demonstrations were
added to the extraction prompt.

## Results

| Set | Baseline core F1 | Adaptive core F1 | Baseline exact | Adaptive exact |
| --- | ---: | ---: | ---: | ---: |
| Real 22 | .7111 | .6667 | .3182 | .2273 |
| Synthetic 46 | .9508 | .9206 | .8696 | .7826 |

Real exact gained one case and lost three. Synthetic exact gained zero and lost
four. Schema validity remained 100% on both sets. Real core precision stayed
at .6667 and recall fell from .7619 to .6667. The required real core F1 above
.7273 and exact at least .3636 were not reached. Mean measured latency was
4.64→4.57 seconds on real and 5.00→5.17 seconds on synthetic inputs. Timing
was not controlled for background load.

The fail-closed monitor used a 85°C GPU limit, 90% RAM limit, 30 GiB disk reserve
and midnight UTC deadline. Sampled peaks were 60°C, 86.2% RAM and 3941 MiB
device memory. Minimum free disk was 98.1 GiB. Five-second sampling can miss
short peaks. Jobs used below-normal Windows priority.

## Evidence

Selection SHA-256 `680468c7ea4bf6d049131e3203b6605468aaac47686437d190a937887c8f3475`.
Local predictions, paired scores and monitor logs are under
`%LOCALAPPDATA%/TenderAI-adaptive/`. This is a development comparison with small
previously inspected sets. No independent generalization claim is established.
