| System | Valid JSON | Within budget | Calories ±10% | Protein ±10% | No excluded food | All constraints met (feasible) | All constraints met (all) | No repeated food | Distinct foods used | Mean reward | Latency p50, bf16 (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Base model, zero-shot | 99.0% | 98.5% | 3.0% | 7.5% | 91.5% | 0.6% | 0.5% | 97.5% | 30/92 | -1.45 | 4.33 |
| Base model, few-shot (3 examples) | 62.5% | 53.5% | 11.5% | 12.5% | 52.0% | 0.0% | 0.0% | 16.5% | 37/92 | -2.19 | 4.31 |
| SFT (QLoRA) | 100.0% | 97.5% | 41.5% | 29.0% | 89.5% | 15.6% | 14.5% | 69.0% | 27/92 | -1.09 | 4.23 |
| SFT + GRPO v1 (before the reward fix) | 100.0% | 100.0% | 54.5% | 52.0% | 96.5% | 28.9% | 27.0% | 0.0% | 7/92 | -1.27 | 4.07 |
| SFT + GRPO v2 (300 steps) | 100.0% | 99.5% | 48.0% | 38.0% | 94.0% | 19.4% | 18.0% | 100.0% | 17/92 | -0.93 | 4.53 |
| SFT + GRPO v2 (800 steps, final) | 100.0% | 98.5% | 62.5% | 60.5% | 95.0% | 38.9% | 35.0% | 99.5% | 31/92 | -0.69 | 4.63 |
| MILP solver (ceiling) | 99.5% | 99.5% | 92.5% | 93.5% | 99.5% | 98.3% | 90.5% | 99.5% | 90/92 | 0.06 | 0.28 |

AWQ 4-bit on vLLM, one request at a time, all 200 test requests including the 20 hard ones:

| Model | Generation | All constraints met | Within budget | p50 (s) | p95 (s) | Max (s) | Under 2 s |
|---|---|---|---|---|---|---|---|
| GRPO v2, 800 steps (final) | greedy, 1 menu | 32.0% | 97.5% | 1.481 | 1.572 | 1.622 | 100% |
| GRPO v2, 800 steps (final) | best-of-4 (verifier picks) | 51.0% | 97.5% | 1.611 | 1.682 | 1.737 | 100% |
| GRPO v2, 800 steps (final) | best-of-8 (verifier picks) | 68.0% | 98.0% | 1.684 | 1.756 | 1.804 | 100% |
| GRPO v2, 300 steps | greedy, 1 menu | 15.0% | 98.0% | 1.469 | 1.501 | 1.513 | 100% |
| GRPO v2, 300 steps | best-of-4 (verifier picks) | 31.5% | 97.5% | 1.574 | 1.653 | 1.736 | 100% |
| GRPO v2, 300 steps | best-of-8 (verifier picks) | 49.0% | 99.5% | 1.64 | 1.693 | 1.804 | 100% |
