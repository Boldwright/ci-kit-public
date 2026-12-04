# Research Gate run 66796

**Decision it informs:** Which automated checks on LLM-written research summaries belong in code as hard gates, and which stay with a model reviewer as flags.
**What the PR did with it:** pr-summary now checks that a research record states its run's figures word for word from the evidence item each line cites, with the same citation ledger the engine uses (Boldwright/n8n-platform PR #32). No study measured figure-to-citation checking (item 43), and LLM judges agree with humans only 62% to 71% overall (item 37), so a verifiable fact is checked in code, not judged. The evidence file `66796.evidence.json` sits next to this record.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **66796**, 2026-10-29 19:09 UTC, engine b10aad17
- Verdict **APPROVED**, confidence HIGH, panel approval 75 (4 seats), cost $0.15155, revised once (first panel HOLD)
- Engine integrity: ok, parse_error false
- Evidence: 67 items (43 web retrieval, 24 academic, abstract level)

## Question as asked

What does peer-reviewed and empirical research show about automated methods for detecting inaccurate, unsupported, or hallucinated claims in large language model output, applicable in software testing and continuous integration settings? Cover claim-to-source attribution and entailment checks (including numeric figure-to-citation verification), execution-based verification, self-consistency, LLM-as-judge reliability and known judge biases, golden-set and regression evaluation design, and uncertainty signals as error predictors. Report study design, sample size and measured detection performance. Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about automated methods for detecting inaccurate, unsupported, or hallucinated claims in large language model output, covering claim-to-source attribution and entailment checks including numeric figure-to-citation verification, execution-based verification of generated code or infrastructure changes, self-consistency and sampling-disagreement methods, LLM-as-judge reliability and known judge biases, golden-set and regression evaluation design including set size and reference staleness effects, and uncertainty or confidence signals as error predictors? For each method, what study designs, sample sizes, and measured detection performance metrics such as precision, recall, false-positive rate, and agreement with human raters have been reported? What findings contradict common advice, and where is the evidence weak, contested, or absent?

## What the evidence says (paraphrased, item numbers are evidence positions)

- [43] No precision, recall or human-agreement figure for numeric figure-to-citation verification was found. Retrieval-step note, not a paper.
- [37] LLM judges agreed with human raters 47% to 78% by category, 62% to 71% overall, and were sensitive to simple artifacts (ACL 2025).
- [38] Rating Roulette: low intra-rater reliability for LLM judges across repeated runs (Findings of EMNLP 2025).
- [17], [18] GPT-4 judge over 80% agreement on MT-Bench and Chatbot Arena, with position, verbosity and self-enhancement bias (NeurIPS 2023).
- [25] A claim-decomposition, retrieval and NLI verifier on 19,998 FEVER claims reached label accuracy 0.5246 but evidence F1 0.0514.
- [40] Reasoning-based detectors lose at strict low false-positive operating points (arXiv 2025).

## Where the evidence is weak or absent

- No study measures figure-to-citation checking itself, or golden-set size and reference staleness.
- The run's own draft mislabelled LogSage (item 41) as execution-based and computed an F1 (0.88) no item states; both are in the AI Consulting record claude/llm-accuracy-pipeline-research-2026-10-29.md.

## Panel and engine flags

- First panel HOLD on "roughly 50% ... appears in no evidence item"; item 7 states it. The reviser deleted it. This PR's override test reproduces that shape.
- [direction_and_arithmetic] "contradicted by 2025 findings" overstates a comparison across different tasks; "F1 ~0.88" is self-computed.
