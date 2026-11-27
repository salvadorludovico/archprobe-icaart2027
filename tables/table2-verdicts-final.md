Scoring: `nocredit` (post-review replica model); thresholds 10 pp, leak 0.1. Verdicts are conditional on this scoring: see `results/processed/` for the other three.

| Hypothesis | Model | Statistic | 95% CI | Verdict |
|---|---|---|---|---|
| HW1 | 3.7 Flash | Inv(L0)−Inv(L3) = -11.3 pp | [-24.5, 1.0] | inconclusive |
| HW2 | 3.7 Flash | Leak L2 = 32 [5, 78]; L3 = 79 [66, 91] | — | supported |
| HW1 | 3.1 Pro | Inv(L0)−Inv(L3) = -0.8 pp | [-2.1, 0.0] | below threshold |
| HW2 | 3.1 Pro | Leak L2 = 22 [5, 48]; L3 = 52 [39, 65] | — | supported |
| HW1 | 2.5 Flash | Inv(L0)−Inv(L3) = 0.1 pp | [-7.4, 8.2] | below threshold |
| HW2 | 2.5 Flash | Leak L2 = 22 [0, 60]; L3 = 25 [11, 40] | — | supported |

Aggregate (≥2 of 3 models): {'HW1': 'INCONCLUSIVE', 'HW2': 'SUPPORTED'}
