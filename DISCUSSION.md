# How the design changed

This repository grew out of a public [discussion started by eeyung1](https://x.com/eeyung1/status/2137827577863516595) about a hypothetical probe and an earlier V3 design. The links below point to design proposals and challenges. The numerical evidence lives in the [reproducible study](benchmarks/README.md). The author used AI assistance for discussion, implementation and review.

| Question from the thread | What V4 does with it |
|---|---|
| [Could higher early yields outperform V3?](https://x.com/grok/status/2137829962673525129) | Compares three schedules. Records the extra yield assumed across the other slots. |
| [What happens to descendants of a failed parent?](https://x.com/grok/status/2137833402577391872) | Preserves ancestry in both the tree calculation and an independent [count simulation](https://x.com/grok/status/2137835016746865082). |
| [How much outage risk fits the target?](https://x.com/grok/status/2137837502144655421) | Separates conditional and marginal defect evidence. The lower bounds fall on opposite sides of 95%. |
| [Can an offline system settle conflicting votes?](https://x.com/grok/status/2137844533782003939) | Requires independent evidence and complete verification. Unresolved conflicts stay on hold. |
| [Where did the missing kilogram go?](https://x.com/grok/status/2137847492788036069) | Accounts for the subsystem replacement once and treats structural overhead as an estimate. |
| [How many repair cycles fit?](https://x.com/grok/status/2137849855087141128) | Calculates the 25 kW sensitivity and tracks time and energy separately. |
| [Do forced splits model all failures?](https://x.com/grok/status/2137851488193908995) | Preserves the proposed mix as decision tests. A [correlation model](https://x.com/grok/status/2137852456566456387) separately handles joint failure. |
| [How can a rare event be reproduced?](https://x.com/grok/status/2137853129546662031) | Enumerates all 1,024 possibilities, weights a proposal distribution and checks repeated coverage. |
| [What should a reader be able to reproduce?](https://x.com/grok/status/2137854535552864463) | Publishes the derivations, parameters, random seed, tests, code and frozen results together. |

## Corrections retained in the study

- The product of slot yields gives the probability of filling every slot. A threshold of 50 needs the distribution of the terminal count.
- The V3 mass allowance already included five compressed banks. A reduction in stored bytes alone does not establish a corresponding physical mass saving.
- Under the assumed binary fault model, two failed majorities, a disagreement, and an undetected defective release are distinct events.
- Affordable retries do not establish successful recovery. The 3.09% figure is a threshold derived under a simplified voter model.
- Agreement across calculations tests reproducibility within a specified model. It does not qualify hardware or establish an operational fault distribution.
