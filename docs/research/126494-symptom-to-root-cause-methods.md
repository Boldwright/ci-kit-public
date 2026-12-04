# Research Gate run 126494

**Decision it informs:** whether the 5 whys is the right root cause method for pr-summary to require of a fix PR, or whether a more systematic, machine-checkable method exists (Thor 2026-11-13).
**What the PR did with it:** a fix PR first says how the failure was reproduced (a failing test, a bisected commit, or a diff against a known-good run), then gives the 5 whys as the explanation. Isolation against a baseline is the most mechanical and best documented step; the whys explain what isolation cannot.

Delta debugging and git bisect isolate the failure-inducing change against a known-good baseline [1]. Automated diagnosis is uneven: one crash analyzer reached precision 1.00 on 12 of 25 faults but 0.14 and 0.24 on two, and needed manual inspection [2] [7]. Experimental assumptions inflated the measured effectiveness of 19 fault-localization techniques by up to 38% [4], so lab results overstate practice. No study in the results compares any method with the 5 whys on finding the true cause or preventing recurrence, and Kepner-Tregoe, STAMP/CAST and fault trees are absent from the software evidence.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **126494**, run 2026-11-13 16:52 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 75, revised once
- Evidence file: `docs/research/126494.evidence.json` (the first 7 items, in the engine's order)

## Question as researched

What do peer-reviewed and empirical studies show about systematic root-cause analysis methods applicable by software engineers or automated agents—including scientific-method or hypothesis-testing loops, git bisect and delta debugging, differential diagnosis against a known-good baseline, fault tree and causal graph analysis, Kepner-Tregoe is/is-not analysis, and STAMP/CAST—compared with the 5 Whys, across dimensions of accuracy in identifying true causes, prevention of recurrence, and suitability for automated verification? What study designs, sample sizes, and effect sizes exist? What findings contradict common practitioner advice? Where is the evidence weak, contested, or absent?

## Panel and engine flags

- The draft's revision notes reprint a figure (20) that is in no source; this record does not use it.
- [3] is an arXiv preprint; [5] has no confirmed venue.

## Sources
1. IEEE Computer Society, Simplifying and Isolating Failure-Inducing Input, https://www.computer.org/csdl/journal/ts/2025/03/10859156/23X97jMgYjm
2. USENIX Security, AURORA, https://www.usenix.org/system/files/sec20fall_blazytko_prepub.pdf
3. Causal Testing (preprint), http://arxiv.org/pdf/1809.06991.pdf
4. ICSE, Evaluating the Impact of Experimental Assumptions in Automated Fault Localization, https://dl.acm.org/doi/pdf/10.1109/ICSE48619.2023.00025
5. Revisiting Test Cases to Boost Generate-and-Validate Program Repair, https://www.academia.edu/104606575/Revisiting_Test_Cases_to_Boost_Generate-and-Validate-Program-Repair
6. Survey on Models and Techniques for Root-Cause Analysis (preprint), https://arxiv.org/pdf/1701.08546.pdf
7. Same AURORA study, manual triage
