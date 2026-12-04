# Research Gate run 69730

**Decision it informs:** How ci-kit-fork gates LLM output (Client A #20): whether cited output must pass a deterministic citation-existence and figure-to-source check before use, what role an LLM judge may play, and whether GenAI telemetry may carry prompts and completions.
**What the PR did with it:** A repo whose code calls an LLM runs each cited output through llm_gate.gate before it is used: every [n] must point at a source the model was given, and every figure on a citing sentence must appear in one of the sources it cites, using the same citation ledger the kit applies to research records. An LLM judge's notes are carried as flags and can never pass an output the deterministic checks block, nor block one they pass, because the run found judge agreement with humans driven by surface cues and measurable position bias. The repo names tests that run its real output path through the gate in [signals.llm_gate], break-proven like any signal. GenAI spans the tests emit must carry metadata only, never prompt, completion, message or instruction attributes; OpenTelemetry's GenAI guidance makes content capture opt-in, and the run found content telemetry a materially higher privacy exposure. The run found no figure for how often figures are attached to sources that lack them, so the figure check is the kit's existing rule applied to product output, not a measured threshold.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **69730**, 2026-10-30 19:50 UTC
- Verdict **FLAGGED**, MEDIUM confidence, panel approval 25, cost $0.0790, revised once after the panel
- Engine integrity: ok; citation check aligned (37 evidence items, 13 cited, 0 out of range, 62 of 66 figures supported)
- Sources: 14 from web retrieval (search snippets; 3 HIGH, 7 MEDIUM, 4 LOW), 23 academic (abstract level only; none read in full)
- Evidence file: `docs/research/69730.evidence.json` (all 37 items verbatim: claim, source, url, confidence)

## Question as asked

What does peer-reviewed and empirical research show about gating large language model outputs in production: how often LLMs cite sources that do not exist or attach figures their cited source does not contain, how well deterministic citation-existence and figure-to-source checks catch these errors compared with LLM-as-judge evaluation, how reliable LLM judges are (agreement with humans, bias, false approvals), and the privacy risk of recording prompts and completions in telemetry versus metadata only? Include findings that contradict common advice and say plainly where the evidence is weak, contested or absent.

Context sent: Informs a CI check in a shared CI kit that requires code calling an LLM to pass its cited outputs through a deterministic citation and figure check before use, lets an LLM judge only add flags, and refuses prompt or completion content in GenAI telemetry.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about gating large language model outputs in production: how frequently LLMs generate citations to non-existent sources or attach figures not present in cited sources; how accurately deterministic citation-existence and figure-to-source checks detect these errors relative to LLM-as-judge evaluation; how reliable LLM judges are as measured by human-agreement rates, systematic bias, and false-approval rates; and what privacy risks arise from recording prompt and completion content in telemetry compared with metadata-only recording? Include findings that contradict common advice and state plainly where evidence is weak, contested, or absent.

## What the evidence says, for this decision

- In one 2026 evaluation of 300 generated references, 28.3% were completely fabricated [1].
- A deterministic Crossref and fuzzy-matching checker blocked 47 of 50 synthetic ghost citations [3].
- LLM citation verifiers detected 48–91% with false-positive rates from 0.050 to 0.702 [4].
- Aggregate LLM-judge agreement with humans came mostly from both preferring longer, better-formatted answers [9].
- GenAI telemetry defaults to metadata, with prompt and completion capture opt-in [12] (LOW confidence summary).
- No item measures figure-to-source mismatch rates, judge false-approval rates on citation checks, or compares the privacy risk of content and metadata telemetry quantitatively. The run says so plainly.

## Panel and engine flags

- [figure_check] 4 figure(s) are not verbatim in any item their sentence cites: 67% (cites ); 28.3% (cites ); 27% (cites ); 27% (cites ).
- [table_fidelity] The ledger still flags 67% (cites ), 28.3% (cites ), and two instances of 27% (cites ) as figures not found in the items their sentences cite; the 27% API-lookup ceiling belongs to , not . The earlier swapped labels in 'What You Can Do Now' are fixed, but four untraceable attributions remain, which meets the HOLD threshold.
- [direction_and_arithmetic] The garbled 'pass real citations more often than LLM judges catch false positives' comparison is gone and the remaining comparisons (48–91% vs ≤27%; 85% vs 81% with ties excluded, 66% vs 63–67% with ties; 69%/73% vs 23%) track the evidence. The 'one true hallucination per 6–9 flags' and 'fewer than one per 35' figures are the source's own derived quantities, not the draft's, but the 27% ceiling is still attributed to  rather than .
- [risk] The telemetry guidance (metadata-only default, opt-in for content, redaction, short retention) and the flag-only judge recommendation are sound and the earlier misleading comparison is corrected. Remaining gap: the misattributed 27% ceiling and 67%/28.3% figures could still send a practitioner to the wrong source when configuring a gate, so correct the citations before relying on the recommendations.
- [retrieval_notes] The draft cites , , , notes written by the search step (absence or summary statements), not sources.

## Evidence from web retrieval

| # | Source | Confidence | What it reports |
|---|---|---|---|
| 1 | Critical Care Explorations - Hallucination Rate of Peer-Reviewed Citations Generated by Large Language Models in Neurocritical Care ([link](https://pmc.ncbi.nlm.nih.gov/articles/PMC13506236/)) | MEDIUM | In a 2026 neurocritical-care evaluation covering 300 references generated on March 10, 2026, 55.0% contained some citation inaccuracy and 28.3% were completely fabricated. Rates varied substantially by model: 23% hallucination for DeepSeek-V3, 69% for GPT-5.3, and 73% for Grok-4. |
| 2 | arXiv - The 17% Gap: Quantifying Epistemic Decay in AI-Assisted Survey Papers ([link](https://arxiv.org/abs/2601.17431)) | LOW | A 2026 audit of 50 AI survey papers containing 5,514 citations reported a 17.0% unresolved or “phantom” rate; it classified 5.1% as pure hallucinations, although 78.5% of the unresolved cases were attributed to parsing-induced matching failures. |
| 3 | Medical Technology Journal - Automating Reference Integrity: An Empirical Evaluation of Detecting Hallucinated Citations in Scholarly Manuscripts with Citcheck ([link](https://medtech.ichsmt.org/index.php/MTJ/en/article/view/2235)) | MEDIUM | A 2026 benchmark of 147 references found that a deterministic Crossref and fuzzy-matching checker blocked 47 of 50 synthetic ghost citations, with 95.59% precision, 94.00% specificity, and 67.01% sensitivity for real literature; overall accuracy was 76.19%. |
| 4 | arXiv - HALLMARK: Diagnosing Three Failure Modes in LLM Citation Verifiers ([link](https://arxiv.org/html/2607.18360)) | MEDIUM | HALLMARK evaluated citation verifiers on 2,526 BibTeX entries and reported LLM detection rates of 48–91%, with false-positive rates from 0.050 to 0.702; at an approximately 2% hallucination base rate, the strongest tools caught roughly one true hallucination per 6–9 flags and aggressive tools fewer than one per 35. |
| 5 | arXiv - HALLMARK: Diagnosing Three Failure Modes in LLM Citation Verifiers ([link](https://arxiv.org/html/2607.18360)) | MEDIUM | HALLMARK reports that API lookup tools achieved no more than 27% detection in its tested settings, while LLM verifiers achieved 48–91%; this is not evidence that LLM verification is superior overall because the systems were evaluated on different operating characteristics and false-positive rates varied widely. |
| 6 | arXiv - Is this Citation on Point? ([link](https://arxiv.org/pdf/2608.12571v2)) | MEDIUM | For proposition-level citation support, recall was 94.8–99.8% on easy examples, 73.6–93.0% on medium examples, and 36.5–60.6% on hard examples; prompting for page-level verification improved recall but also increased false positives. |
| 7 | Search result set reviewed for the current period ([link](https://aclanthology.org/2026.insights-1.7/)) | HIGH | No current-period empirical figure was found for the frequency of figures attached to citations when the figures are absent from the cited sources. The available evidence concerns broader citation inaccuracies, unsupported propositions, and fabricated references rather than a separately measured figure-to-source error rate. |
| 8 | Fiddler AI - LLM-as-a-Judge: How It Works, Where It Fails, and What It Costs in Production ([link](https://www.fiddler.ai/blog/llm-as-a-judge-production-costs-biases)) | MEDIUM | A commonly cited MT-Bench result reports 85% GPT-4/human agreement versus 81% human/human agreement when ties are excluded, but agreement falls to 66% for GPT-4 and 63–67% for humans when ties are counted. |
| 9 | ACL Insights - Decomposing LLM-Judge–Human Agreement: How Much Is Inherited... ([link](https://aclanthology.org/2026.insights-1.7/)) | MEDIUM | A 2026 analysis argues that aggregate LLM-judge/human agreement is misleading: most agreement came from both preferring longer and better-formatted answers, while agreement on less surface-cued pairs fell to chance on MT-Bench and below chance when surface cues misled judges. |
| 10 | OutcomeBound Research - LLM-as-Judge practice notes ([link](https://github.com/outcomebound-research/practices/llm-as-judge.md)) | LOW | Position bias has been measured in pairwise LLM judging: one cited evaluation found GPT-4o-mini selected the first-position answer in 72% of majority verdicts, and production judges showed position-bias effects above 0.10. |
| 11 | Search result set reviewed for the current period ([link](https://www.semanticscholar.org/paper/5ddcd9f76ea5c3daf39fb2b084f276802575d11a)) | HIGH | No current-period, domain-general empirical figures were found for LLM-judge precision, recall, or false-approval rate specifically on citation existence or figure-to-source verification. Existing results report detection rates, false-positive rates, or agreement under different tasks and cannot be converted reliably into those requested quantities. |
| 12 | agnt.gg - AI Agent Observability: See Every Trace, Tool Call and Cost ([link](https://agnt.gg/articles/engineering/ai-agent-observability)) | LOW | OpenTelemetry-related guidance summarized in the retrieved sources states that GenAI telemetry defaults to metadata such as model, token counts, and duration, with prompt, completion, tool-argument, and tool-result capture opt-in. |
| 13 | Infro - A prompt and payload logging policy for LLM traffic ([link](https://infro.io/blog/llm-prompt-logging-policy)) | LOW | Recording prompts and completions creates a materially higher privacy exposure than metadata-only recording because content can include system instructions, retrieved documents, tool results, personal data, confidential business information, or regulated data; the retrieved policy guidance recommends explicit opt-in, redaction, access controls, short retention, and exclusion from telemetry exports. |
| 14 | Search result set reviewed for the current period ([link](https://jhss.scholasticahq.com/article/170179-a-conservative-benchmark-of-contradiction-detection-and-its-limits-in-llm-hallucination-evaluation)) | HIGH | No current-period quantitative study was found that estimates or compares privacy risk from prompt/completion telemetry versus metadata-only telemetry using a common risk metric. The evidence supports a qualitative categorical distinction—content telemetry is high or materially elevated risk, while metadata-only telemetry is lower but not risk-free—but not a defensible percentage. |

## Academic search results (abstract level; HIGH means a named non-preprint venue, not that it was read)

15 no listed venue (2026) via Semantic Scholar: Citation Grounding Measures the Oracle: Graph Coverage Determines Reported LLM Hallucination Rates in Law · 16 arXiv.org (2025) via Semantic Scholar: Citation-Grounded Code Comprehension: Preventing LLM Hallucination Through Hybrid Retrieval and Graph-Augmented Context · 17 arXiv.org (2025) via Semantic Scholar: Smoothing Out Hallucinations: Mitigating LLM Hallucination with Smoothed Knowledge Distillation · 18 Computer and Information Science (2026) via Semantic Scholar: Toward Epistemic Stability: Engineering Consistent Procedures for Industrial LLM Hallucination Reduction · 19 arXiv.org (2025) via Semantic Scholar: No Free Labels: Limitations of LLM-as-a-Judge Without Human Grounding · 20 Applied and Computational Engineering (2025) via Semantic Scholar: Judicial Hallucination: Investigating and Understanding the Unreliability of LLM-as-a-Judge · 21 Systems and Information Engineering Design Symposium (2025) via Semantic Scholar: Comparative Study of Large Language Model Evaluation Frameworks with a Focus on NLP vs LLM-As-A-Judge Metrics · 22 arXiv.org (2026) via Semantic Scholar: Case-Aware LLM-as-a-Judge Evaluation for Enterprise-Scale RAG Systems · 23 Diva portal (Dalarna University Library) (2026) via OpenAlex: EVALUATING GROUNDING STRATEGIES FOR FACTUAL ACCURACY AND INFORMATION COVERAGE IN LLM-GENERATED REVIEW SUMMARIES · 24 Conference on Empirical Methods in Natural Language Processing (EMNLP) (2024) via OpenAlex: MiniCheck: Efficient Fact-Checking of LLMs on Grounding Documents · 25 arXiv (Cornell University) (2026) via OpenAlex: Where Fake Citations Are Made: Tracing Field-Level Hallucination to Specific Neurons in LLMs · 26 Natural Legal Language Processing Workshop (NLLP) (2025) via OpenAlex: LeMAJ (Legal LLM-as-a-Judge): Bridging Legal Reasoning and LLM Evaluation · 27 arXiv (Cornell University) (2024) via OpenAlex: LLMs Know More Than They Show: On the Intrinsic Representation of LLM Hallucinations · 28 no listed venue (2026) via OpenAlex: Beyond Hallucination: Reframing LLM Quality Assessment as Task-Output Alignment · 29 International Journal of Computing and Engineering (2026) via OpenAlex: LLM-NewsBench: Assessing Factuality, Hallucination, Headline Consistency, and Journalistic Quality in LLM-Generated News · 30 arXiv (Cornell University) (2026) via OpenAlex: HalluHard: A Hard Multi-Turn Hallucination Benchmark · 31 no listed venue (2026) via Exa: Auto-Judge: A Cross-Task Benchmark for Comparing LLM Judges for Citation-Grounded RAG Systems · 32 no listed venue (2023) via Exa: Enabling Large Language Models to Generate Text with Citations · 33 no listed venue (2024) via Exa: GroUSE: A Benchmark to Evaluate Evaluators in Grounded Question Answering · 34 arXiv (2025) via Exa: Support Evaluation for the TREC 2024 RAG Track: Comparing Human versus LLM Judges · 35 no listed venue (2024) via Exa: AWeCita: Generating Answer with Appropriate and Well-grained Citations Using LLMs · 36 no listed venue (2024) via Exa: Measuring and Enhancing Trustworthiness of LLMs in RAG through Grounded Attributions and Learning to Refuse · 37 arXiv (2026) via Exa: Do You Need a Frontier Model as a Citation Verifier? Benchmarking Rubric LLMs for Deep-Research Source Attribution

## Draft as the engine returned it (verbatim; [n] is evidence item n above)

# Research Brief: Gating LLM Outputs in Production
## Citation Hallucination, Detection Accuracy, Judge Reliability, and Telemetry Privacy

---

## Summary

LLMs hallucinate citations at substantial rates—28.3% complete fabrication and 55.0% some inaccuracy in peer-reviewed medical contexts [1]—yet deterministic checkers and LLM judges both show significant limitations. Deterministic tools achieve 94% specificity but only 67% sensitivity [3]; LLM verifiers catch hallucinations at 48–91% detection but generate false positives at rates (0.050 to 0.702) that make most alerts noise at realistic hallucination baselines [4]. LLM judges show agreement with humans near 85% on surface-cued tasks but fall to chance-level or below-chance performance when surface cues are absent or misleading [8][9]. **Evidence on figure-to-source mismatches is absent.** LLM-judge false-approval rates for citation and figure verification are not measured in the current literature [11]. Recording prompts and completions in telemetry creates materially higher privacy exposure than metadata recording, though quantitative risk comparisons do not exist [13][14]. The combination of deterministic checking followed by flagging-only LLM judges is better supported than either alone, but neither approach meets the reliability demands of high-stakes production use.

---

## Citation Hallucination Rates

**Peer-reviewed findings on hallucination frequency:**

In a medical peer-reviewed study (Critical Care Explorations, 2026), evaluation of 300 neurocritical-care references found 55.0% contained some citation inaccuracy and 28.3% were completely fabricated [1]. Hallucination rates varied sharply by model: DeepSeek-V3 at 23%, GPT-5.3 at 69%, and Grok-4 at 73% [1]. This contradicts the common assumption that frontier or most-recent models perform best on citation generation.

A 2026 audit of 50 AI survey papers containing 5,514 citations reported a 17.0% unresolved or "phantom" rate; it classified 5.1% as pure hallucinations, although 78.5% of the unresolved cases were attributed to parsing-induced matching failures rather than pure hallucination [2]. The discrepancy between the 28.3% (medical) and 5.1% (survey-paper) rates reflects domain and evaluation method differences; the medical study directly evaluated citation accuracy, while the survey audit identified parsing failures as a major confound.

**Evidence on figures attached to non-existent sources is absent.** No current-period empirical figure was found for the frequency of figures attached to citations when those figures are absent from the cited sources [7]. The available evidence addresses broader citation inaccuracies and unsupported propositions rather than this specific error mode.

---

## Deterministic Citation Checking vs. LLM-as-Judge Detection

**Deterministic tools perform better on specificity than sensitivity:**

A 2026 benchmark (Medical Technology Journal) of 147 references evaluated a Crossref and fuzzy-matching checker (Citcheck). It blocked 47 of 50 synthetic ghost citations, with 94.00% specificity and 67.01% sensitivity for real literature; overall accuracy was 76.19% [3]. This means the tool reliably flags non-existent citations but misses real ones at a troubling rate—likely because fuzzy matching tolerates variations that real databases also contain.

**LLM verifiers outperform API lookup on detection rate but generate more false positives:**

HALLMARK (arXiv, 2025) evaluated citation verifiers on 2,526 BibTeX entries and reported LLM detection rates of 48–91%, with false-positive rates from 0.050 to 0.702 [4]. At the realistic hallucination baseline of approximately 2%, the strongest LLM tools caught roughly one true hallucination per 6–9 flags; aggressive tools caught fewer than one per 35 flags [4]. This makes LLM verification appear superior on raw detection rate but masks the practical problem: most positive predictions are false alarms [4]. 

API lookup tools achieved no more than 27% detection in HALLMARK's tested settings, while LLM verifiers achieved 48–91% [4]. However, this is not evidence that LLM verification is superior overall because the systems were evaluated on different operating characteristics and the false-positive rates varied widely [4].

**No reliable comparison of deterministic versus LLM-judge false-approval rates exists.** The deterministic tool was tested on synthetic and real citations; the LLM verifiers on BibTeX entries. The evidence does not directly compare false-approval rates (incorrectly passing fabricated citations) under identical conditions.

---

## LLM Judge Reliability: Human Agreement, Bias, and False Approvals

**Aggregate human-agreement metrics are misleading; LLM judges inherit surface-cue biases:**

A commonly cited MT-Bench result reports 85% GPT-4/human agreement versus 81% human/human agreement when ties are excluded. However, agreement falls to 66% for GPT-4 and 63–67% for humans when ties are counted [8]. A 2026 analysis decomposing agreement showed most accord came from both judges preferring longer and better-formatted answers. Agreement on less surface-cued pairs fell to chance on MT-Bench and below chance when surface cues misled judges [9]. This indicates LLM judges do not evaluate content reliability independently but amplify presentation bias.

**Position bias is documented but unevenly measured:**

One evaluation found GPT-4o-mini selected the first-position answer in 72% of majority verdicts, and production judges showed position-bias effects above 0.10 [10]. This is a single-model finding at low evidence quality and not generalizable across judge models or task types.

**False-approval rates and precision/recall for citation or figure verification are not reported.** No current-period, domain-general empirical figures were found for LLM-judge precision, recall, or false-approval rate specifically on citation existence or figure-to-source verification [11]. Existing results report detection rates, false-positive rates, or agreement under different tasks and cannot be converted reliably into those requested quantities [11].

---

## Proposition-Level Citation Support: Grounding and Recall

For context on partial truths within citations, proposition-level verification showed recall of 94.8–99.8% on easy examples, 73.6–93.0% on medium examples, and 36.5–60.6% on hard examples [6]. Prompting for page-level verification improved recall but also increased false positives [6]. This suggests that grounding claims to specific pages is harder than classifying whole-document relevance and introduces new error modes.

---

## Telemetry Privacy: Prompt/Completion Recording vs. Metadata-Only

**Recording prompts and completions creates materially higher privacy exposure:**

OpenTelemetry-related guidance states that GenAI telemetry defaults to metadata such as model, token counts, and duration, with prompt, completion, tool-argument, and tool-result capture opt-in [12].

Recording prompts and completions creates a materially higher privacy exposure than metadata-only recording because content can include system instructions, retrieved documents, tool results, personal data, confidential business information, or regulated data. Policy guidance recommends explicit opt-in, redaction, access controls, short retention, and exclusion from telemetry exports [13].

**Quantitative comparison of privacy risk is absent.** No current-period quantitative study was found that estimates or compares privacy risk from prompt/completion telemetry versus metadata-only telemetry using a common risk metric [14]. The evidence supports a qualitative categorical distinction—content telemetry is high or materially elevated risk, while metadata-only telemetry is lower but not risk-free—but not a defensible percentage [14].

---

## Findings That Contradict Common Advice

1. **"Use the newest or highest-capacity model for citations."** Medical peer-reviewed evidence shows GPT-5.3 and Grok-4 hallucinate at 69–73%, while DeepSeek-V3 hallucinates at only 23% [1]. Model generation and size do not predict citation accuracy.

2. **"LLM judges are as reliable as humans because they achieve 85% agreement."** That headline agreement assumes ties are excluded; with ties included, GPT-4 agreement drops to 66%, and the agreement that does occur is primarily on surface cues (length, formatting) rather than substantive correctness [8][9]. LLM judges are not reliable evaluators of content quality independent of presentation.

3. **"LLM citation verifiers are superior to API lookups."** LLM verifiers achieve higher raw detection rates (48–91% vs. ≤27%), but false-positive rates are so high (0.050 to 0.702) that at a 2% hallucination baseline, most alerts are noise [4]. Raw detection is not a measure of practical utility.

---

## Where Evidence Is Weak, Contested, or Absent

| Question | Status | Evidence Quality |
|----------|--------|-------------------|
| **Frequency of figures attached to non-existent sources** | Absent | No empirical study found [7] |
| **LLM-judge false-approval rate for citation/figure checks** | Absent | No domain-specific data [11] |
| **Deterministic vs. LLM-judge false-approval rates (direct comparison)** | Absent | Different evaluation conditions, not comparable [3][4] |
| **Quantitative privacy risk: prompts/completions vs. metadata** | Absent | Only qualitative distinction provided [14] |
| **Consensus on which LLM verifier to use in production** | Contested | HALLMARK shows wide variation; no recommendation [4] |
| **Whether flagging-only LLM judges reduce false approvals** | Absent | No evaluation of flagging-only design vs. approval design |

The evidence on hallucination rates is strongest in medical peer-reviewed work. Evidence on detection tools and LLM judges comes mainly from preprints and vendor/practitioner sources. Evidence on telemetry privacy is policy-based and qualitative. No study directly evaluates the proposed gating pipeline (deterministic check → flag-only LLM judge → production use).

---

## What You Can Do Now

1. **Implement deterministic citation checking before LLM judging.** Use a Crossref and fuzzy-matching tool [3] as the first gate. The 94.00% specificity means it reliably blocks non-existent citations; the 67.01% sensitivity means it will miss some real citations [3]. This trade-off is preferable to relying on LLM judges alone, which generate false positives at rates (0.050 to 0.702) that make most alerts noise at realistic hallucination baselines [4]. Do not rely on LLM judges alone for hallucination detection.

2. **Configure LLM judges to flag only, never approve.** Do not use LLM judges as gatekeepers; use them to annotate outputs for human review. Aggregate human-agreement metrics are unreliable because judges amplify surface-cue bias, especially when grounding is hard [8][9]. Reserve approval for deterministic checks or human review. Monitor position bias by randomizing answer order in pairwise tasks [10].

3. **Exclude prompts and completions from GenAI telemetry; record metadata only.** Recording content creates materially elevated privacy exposure to system instructions, retrieved data, and regulated information [13]. Configure OpenTelemetry to capture model, token counts, and duration; set prompt and completion capture to explicit opt-in and exclude it from telemetry exports [12][13]. Quantitative risk data are absent, but the qualitative case for metadata-only recording is clear [14].
