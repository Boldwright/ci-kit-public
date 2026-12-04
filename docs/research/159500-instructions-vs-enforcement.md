# Research Gate run 159500

**Decision it informs:** Whether the rule to log unverified facts can live in instruction files alone or needs enforcement in code.
**What the PR did with it:** No study measures instruction-file compliance; agents followed stale instruction files over the code [29]. The rule is enforced by a Stop hook and a pr-summary check, with the instruction text only pointing at them.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **159500**, 2026-11-16, $0.11306
- Verdict **APPROVED**, HIGH confidence, panel approval 100, revised once
- Engine integrity: ok, parse_error false, citation check aligned (13 of 13 figures supported)
- Sources: 52 evidence items, 31 HIGH
- Evidence file: `docs/research/159500.evidence.json` (every evidence item verbatim)

## Question as asked

What does peer-reviewed and empirical research show about how reliably LLM coding agents follow project instructions (repository instruction files such as AGENTS.md or CLAUDE.md, system prompts, skills) over long sessions and across sessions, and how that compares with deterministic enforcement (tool-call hooks, permission rules, pre-commit checks, CI gates)? Cover instruction decay over context length, instruction conflicts, and drift between instruction files and code. Report study design and sample size first, official vendor documentation next, practitioner sources last and labeled. Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical research show about how reliably LLM coding agents follow repository instruction files (such as AGENTS.md or CLAUDE.md), system prompts, and skill definitions over long sessions and across sessions, and how does that reliability compare with deterministic enforcement mechanisms such as tool-call hooks, permission rules, pre-commit checks, and CI gates? What study designs and sample sizes underlie these findings, what do official vendor documents state, and what do practitioner sources (labeled as such) report? What findings contradict common advice, and where is the evidence weak, contested, or absent? Sub-questions: How does instruction-following degrade as context length grows? How are conflicting instructions resolved or ignored? How does drift between instruction files and actual code manifest and accumulate?

## Panel and engine flags

- [retrieval_notes] The draft cites [1], [2], [8], [7], [30], [14], notes written by the search step (absence or summary statements), not sources.

Final feedback: The revision fixes the flagged table-fidelity problem: the [29] claim now uses the source's own wording ('nine of ten choices'), and the 2023 WebAgent figure is correctly rendered as 'over 50%'. The evidence window is now stated up front and vendor/practitioner material is labeled, and the self-confirmation advice is correctly reframed as weak evidence rather than a control. Remaining advisory gaps are minor: the draft still calls AGENTIF [45] 'outside the requested 2022–2025 period' when it is a 2025 study (inside the window), and the 'What You Can Do Now' section mixes policy recommendations with evidence claims without always distinguishing them.

## Evidence items

| # | Claim | Source | Confidence |
|---|---|---|---|
| 1 | No retrieved source provides a 2022, geography-agnostic instruction-following rate for LLM coding agents, AGENTS.md, CLAUDE.md, OpenAI Codex, or Claude. | [Search results reviewed](https://ar5iv.labs.arxiv.org/html/2505.16234) | HIGH |
| 2 | No retrieved source provides a 2022 instruction-decay rate per context window, conflict-resolution accuracy, session-degradation threshold, or drift-violation count for coding agents. | [Search results reviewed](https://code.claude.com/docs/en/memory.md) | HIGH |
| 3 | A specification-heavy-task study evaluated 18 tasks across six LLMs and found GPT-4 F1 falling from 35% to 5% as context increased from 20 to 200 words; it also found identical predictions with and without context in 66.7% of cases. | [When does In-context Learning Fall Short and Why? A Study on Specification-Heavy Tasks](https://arxiv.org/html/2311.08993v1) | MEDIUM |
| 4 | A controlled long-context study reports a U-shaped relationship between relevant-information position and performance, with performance often worst when the information is in the middle of a long context. | [Lost in the Middle: How Language Models Use Long Contexts](https://direct.mit.edu/tacl/article/doi/10.1162/tacl_a_00638/119630/Lost-in-the-Middle-How-Language-Models-Use-Long) | HIGH |
| 5 | Claude Code documentation states that CLAUDE.md files provide persistent project instructions and that AGENTS.md can be loaded as project instructions; the glossary describes these instructions as being loaded at session start after the system prompt. | [Claude Code documentation: How Claude remembers your project; Glossary](https://code.claude.com/docs/en/memory.md) | HIGH |
| 6 | Claude Code documentation lists handlers that may be shell commands, HTTP endpoints, MCP tools, LLM prompts, or subagents, and separately documents managed settings that users cannot override except for narrow exceptions. | [Claude Code documentation: Explore the .claude directory; Glossary](https://code.claude.com/docs/en/claude-directory) | HIGH |
| 7 | The available evidence does not establish that natural-language repository instructions are as reliable as deterministic controls such as permission rules, hooks, pre-commit checks, or CI gates. | [Search results reviewed](https://code.claude.com/docs/en/claude-md) | HIGH |
| 8 | No retrieved 2022 case study or peer-reviewed evaluation measures drift between instruction files and implemented code, including accumulation over repeated sessions. | [Search results reviewed](https://code.claude.com/docs/en/glossary.md) | HIGH |
| 9 | No retrieved 2023 study reports an instruction-following rate for AGENTS.md, CLAUDE.md, or comparable repository instruction files in LLM coding agents. The directly relevant empirical result located is a later AGENTIF benchmark, not eligible for the requested 2023 period. | [AGENTIF: Benchmarking Instruction Following of Large Language Models](https://openreview.net/pdf/57deecf11d8bb85c8b17ce732d5ecee419faacdd.pdf) | HIGH |
| 10 | The 2023 WebAgent study evaluated an LLM-driven web agent, not repository coding agents. It reports a success improvement of over 50% and an 18.7% improvement on MiniWoB++, but neither result measures repository-file instruction adherence. | [A Real-World WebAgent with Planning, Long Context Understanding, and Program Synthesis](https://arxiv.org/abs/2307.12856) | HIGH |
| 11 | A 2023 study of GPT-4 on long-context information extraction found F1 declining from 35% to 5% as context increased from 20 to 200 words, and reported that models sometimes ignored all context or neglected specific words. This is not a coding-agent study and does not establish a token-window decay rate for repository instructions. | [Under review, arXiv:2311.08993](http://arxiv.org/pdf/2311.08993) | MEDIUM |
| 12 | The retrieved 2023 sources provide no conflict-resolution accuracy, instruction-file/code drift count, deterministic-enforcement false-negative rate, or detectable session-length threshold for LLM coding agents. No eligible 2023 figure was found for tool-call hooks, permission rules, pre-commit checks, or CI gates in this comparison. | [Search corpus covering 2023 LLM instruction following, coding agents, hooks, pre-commit, and CI](https://openreview.net/pdf/57deecf11d8bb85c8b17ce732d5ecee419faacdd.pdf) | HIGH |
| 13 | OpenAI’s official Codex documentation states that Codex can use AGENTS.md files for repository navigation, commands, testing, and project practices, and that agents perform best with configured environments, reliable tests, and clear documentation. The documentation also says the system message encourages running tests listed in AGENTS.md but allows a user to request skipping them; this is a vendor description, not an independently measured adherence rate, and it is dated 2025 rather than 2023. | [OpenAI - Introducing Codex](https://openai.com/index/introducing-codex/) | HIGH |
| 14 | The 2023 peer-reviewed or empirical material retrieved does not report longitudinal, multi-session measurements of instruction decay for Claude, OpenAI Codex, or other LLM coding agents, nor does it compare those agents experimentally against hooks, permission rules, pre-commit checks, or CI gates. | [Retrieved 2023 literature and vendor-source results](https://aclanthology.org/2023.emnlp-tutorial.4.pdf) | HIGH |
| 15 | The available 2024 results do not provide a study measuring instruction-following rates for AGENTS.md, CLAUDE.md, or comparable repository instruction files in coding agents. The closest long-context benchmark evaluates instruction following at 10,000–100,000-token inputs, but it is not specific to coding agents or repository manifests. | [LongAlign: A Recipe for Long Context Alignment of Large Language Models](https://aclanthology.org/2024.findings-emnlp.74.pdf) | HIGH |
| 16 | LongAlign reports that its training approach supported contexts up to 64,000 tokens without degradation on the paper’s general benchmarks and improved long-context performance by up to 30%. | [LongAlign: A Recipe for Long Context Alignment of Large Language Models](https://aclanthology.org/2024.findings-emnlp.74.pdf) | HIGH |
| 17 | LongGenBench evaluates instruction adherence in long-form generation at 16,000- and 32,000-token generation lengths across multiple scenarios, but the available result does not report a coding-agent instruction-following percentage or a per-window decay rate. | [LongGenBench: Benchmarking Long-Form Generation in Long Context LLMs](https://arxiv.org/pdf/2409.02076v5.pdf) | MEDIUM |
| 18 | HumanEvalComm reports an empirical study of code-generation communication competence, including whether models ask clarifying questions for ambiguous requirements, and evaluates multiple code models plus an agent approach. | [HumanEvalComm: Benchmarking the Communication Competence of Code Generation for LLMs and LLM Agents](http://arxiv.org/pdf/2406.00215.pdf) | MEDIUM |
| 19 | The available 2024 evidence includes agentic coding workflows that use iterative refinement and visible tests, but no retrieved result reports false-negative rates for pre-commit checks, tool-call hooks, permission rules, or CI gates. | [Planning-Driven Programming: A Large Language Model Programming Workflow](https://arxiv.org/html/2411.14503) | MEDIUM |
| 20 | A later empirical study analyzed 2,303 agent context files from 1,925 open-source repositories, including AGENTS.md and CLAUDE.md, but it is dated 2026 rather than 2024 and therefore does not satisfy the requested period. | [Agent READMEs: An Empirical Study of Context Files for Agentic Coding](https://dl.acm.org/doi/10.1145/3840295) | HIGH |
| 21 | A later controlled ablation study reports 288 evaluated runs across 17 real tasks and three repositories using Claude Code and Codex; it found no measurable correctness improvement from context-injection strategy within bounds of 10–15 percentage points, but it is dated 2026. | [Do Context Files Help Coding Agents? A Two-Agent Ablation Study on Real Repositories](https://ar5iv.labs.arxiv.org/html/2607.27250) | HIGH |
| 22 | A later evaluation reports that context files generally did not improve task success while increasing inference cost by more than 20% on average; traces indicated that agents generally followed the instructions. The result is dated 2026 and is not valid for the requested 2024-only quantitative set. | [Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?](https://www.alphaxiv.org/abs/2602.11988) | HIGH |
| 23 | No qualifying 2025 study in the retrieved results reports an instruction-following rate, decay rate over context, conflict-resolution accuracy, instruction/code violation count, deterministic-enforcement false-negative rate, or detectable-degradation session length for LLM coding agents. | [Retrieved 2025 sources and search results](https://arxiv.org/html/2611.04367v1) | HIGH |
| 24 | OpenAI’s 2025 Codex documentation states that Codex can use AGENTS.md files, applies instructions according to directory scope, and should run specified programmatic checks after changes. It also describes operational requirements such as retrying after pre-commit failure and leaving a clean worktree. | [OpenAI - Introducing Codex](https://openai.com/index/introducing-codex/) | HIGH |
| 25 | The retrieved official Codex material describes AGENTS.md as guidance for navigation, commands, testing, and project practices, but does not provide measured compliance, conflict-resolution, long-session degradation, or cross-session persistence rates. | [OpenAI - Introducing Codex](https://openai.com/index/introducing-codex/) | HIGH |
| 26 | A 2025 paper on guided code generation identifies long sequential reasoning and long-context understanding as limitations that its framework attempts to mitigate, but the retrieved result does not report the requested coding-agent instruction-following metrics. | [Guided Code Generation with LLMs: A Multi-Agent Framework for Complex Code Tasks](https://arxiv.org/pdf/2501.06625.pdf) | MEDIUM |
| 27 | A later empirical study reported 2,303 context files from 1,925 open-source repositories and found testing instructions in 75.9% of files, implementation details in 70.8%, and architecture guidance in 68.1%. | [Agent READMEs: An Empirical Study of Context Files for Agentic Coding](https://dl.acm.org/doi/10.1145/3840295) | HIGH |
| 28 | A later study of 3,387 instruction files from 1,000 repositories found that 42.2% of higher-popularity instruction-bearing repositories maintained multiple formats and that 16.1% of manually examined corresponding section pairs gave divergent guidance. | [Toward an Evidence-Based Template for Agent Instruction Files: An Empirical Study of Adoption, Consistency, and Maintenance](https://arxiv.org/html/2611.02383v2) | HIGH |
| 29 | A later study of 40 projects and two agents reported that agents often followed stale instruction files over existing code, while an added instruction to follow the code shifted behavior toward the code in nine of ten choices. | [Stale Instruction Files Override the Code in Coding Agents](https://arxiv.org/html/2610.30571v1) | MEDIUM |
| 30 | The available evidence does not establish comparative false-negative rates for tool-call hooks, permission rules, pre-commit checks, or CI gates; deterministic mechanisms are described operationally, but no retrieved 2025 study measures their residual escape rates against agent instruction following. | [Retrieved official and research sources](https://arxiv.org/html/2610.31715v2) | HIGH |
| 31 | Scaling LLM Multi-turn RL with End-to-end Summarization-based Context Management. We study reinforcement learning (RL) fine-tuning of large language model (LLM) agents for long-horizon multi-turn tool use, where context length quickly becomes a fundamental bottleneck. | [arXiv.org (2025) via Semantic Scholar](https://doi.org/10.48550/arXiv.2510.06727) | MEDIUM |
| 32 | RoboGPT: An LLM-Based Long-Term Decision-Making Embodied Agent for Instruction Following Tasks. Robotic agents are tasked with mastering common sense and making long-term sequential decisions to execute daily tasks based on natural language instructions. | [IEEE Transactions on Cognitive and Developmental Systems (2025) via Semantic Scholar](https://doi.org/10.1109/TCDS.2025.3543364) | HIGH |
| 33 | Instruction-Following LLM Agent for Simulating Human Memory Retrieval Process in Household Tasks. Human decision-making in dynamic household environments depends on memory retrieval processes that shape action selection and timing. | [Proceedings of the Human Factors and Ergonomics Society Annual Meeting (2026) via Semantic Scholar](https://doi.org/10.1177/10711813261485906) | HIGH |
| 34 | Scaling Long-Horizon LLM Agent via Context-Folding. Large language model (LLM) agents are fundamentally constrained by context length on long-horizon tasks. | [arXiv.org (2025) via Semantic Scholar](https://doi.org/10.48550/arXiv.2510.11967) | MEDIUM |
| 35 | MemAgent: Reshaping Long-Context LLM with Multi-Conv RL-based Memory Agent. Despite improvements by length extrapolation, efficient attention and memory modules, handling infinitely long documents with linear complexity without performance degradation during extrapolation remains the ultimate challenge in long-text processing. | [International Conference on Learning Representations (2025) via Semantic Scholar](https://doi.org/10.48550/arXiv.2507.02259) | HIGH |
| 36 | LIFBench: Evaluating the Instruction Following Performance and Stability of Large Language Models in Long-Context Scenarios. As Large Language Models (LLMs) evolve in natural language processing (NLP), their ability to stably follow instructions in long-context inputs has become critical for real-world applications. | [Annual Meeting of the Association for Computational Linguistics (2024) via Semantic Scholar](https://doi.org/10.48550/arXiv.2411.07037) | HIGH |
| 37 | InCLET: Large Language Model In-context Learning can Improve Embodied Instruction-following. Natural language-conditioned reinforcement learning (NLC-RL) empowers embodied agent to complete various tasks following human instruction. | [Adaptive Agents and Multi-Agent Systems (2025) via Semantic Scholar](https://doi.org/10.5555/3709347.3743852) | HIGH |
| 38 | LIFEBench: Evaluating Length Instruction Following in Large Language Models. While large language models (LLMs) can solve PhD-level reasoning problems over long context inputs, they still struggle with a seemingly simpler task: following explicit length instructions-e.g., write a 10,000-word novel. | [Neural Information Processing Systems (2025) via Semantic Scholar](https://doi.org/10.48550/arXiv.2505.16234) | HIGH |
| 39 | AgentBench: Evaluating LLMs as Agents. The potential of Large Language Model (LLM) as agents has been widely acknowledged recently. | [arXiv (Cornell University) (2023) via OpenAlex](https://doi.org/10.48550/arxiv.2308.03688) | MEDIUM |
| 40 | EASYTOOL: Enhancing LLM-based Agents with Concise Tool Instruction. Siyu Yuan, Kaitao Song, Jiangjie Chen, Xu Tan, Yongliang Shen, Kan Ren, Dongsheng Li, Deqing Yang. | [Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (NAACL-HLT) (2025) via OpenAlex](https://doi.org/10.18653/v1/2025.naacl-long.44) | HIGH |
| 41 | A-Mem: Agentic Memory for LLM Agents. While large language model (LLM) agents can effectively use external tools for complex real-world tasks, they require memory systems to leverage historical experiences. | [neural information processing systems (2025) via OpenAlex](https://doi.org/10.52202/085713-0593) | HIGH |
| 42 | Context Length Alone Hurts LLM Performance Despite Perfect Retrieval. Large language models (LLMs) often fail to scale their performance on long-context tasks performance in line with the context lengths they support. | [arXiv (Cornell University) (2025) via OpenAlex](https://doi.org/10.48550/arxiv.2510.05381) | MEDIUM |
| 43 | Understanding the planning of LLM agents: A survey. As Large Language Models (LLMs) have shown significant intelligence, the progress to leverage LLMs as planning modules of autonomous agents has attracted more attention. | [arXiv (Cornell University) (2024) via OpenAlex](https://doi.org/10.48550/arxiv.2402.02716) | MEDIUM |
| 44 | Do LLMs estimate uncertainty well in instruction-following?. Large language models (LLMs) could be valuable personal AI agents across various domains, provided they can precisely follow user instructions. | [arXiv (Cornell University) (2024) via OpenAlex](https://doi.org/10.48550/arxiv.2410.14582) | MEDIUM |
| 45 | AGENTIF: Benchmarking Instruction Following of Large Language Models in Agentic Scenarios. Large Language Models (LLMs) have demonstrated advanced capabilities in real-world agentic applications. | [no listed venue (2025) via Exa](https://doi.org/10.48550/arxiv.2505.16944) | MEDIUM |
| 46 | ACON: Optimizing Context Compression for Long-horizon LLM Agents. Large language models (LLMs) are increasingly deployed as agents in dynamic real-world environments, where success depends on maintaining precise records of actions and observations. | [no listed venue (2025) via Exa](https://doi.org/10.48550/arxiv.2510.00615) | MEDIUM |
| 47 | On the Multi-turn Instruction Following for Conversational Web Agents. Web agents powered by Large Language Models (LLMs) have demonstrated remarkable abilities in planning and executing multi-step interactions within complex web-based environments, fulfilling a wide range of web navigation tasks.Despite these advancements, the potential for LLM-pow | [no listed venue (2024) via Exa](https://doi.org/10.18653/v1/2024.acl-long.477) | MEDIUM |
| 48 | We Are What We Repeatedly Do: Improving Long Context Instruction Following. Large language model context lengths have grown rapidly in recent years, from 512 tokens in GPT to 2M tokens in Gemini 1.5 Pro.Larger context windows enable models to condition on significantly more input tokens, leading to higher quality responses for some user prompts.However,  | [no listed venue (2026) via Exa](https://doi.org/10.18653/v1/2026.findings-eacl.254) | MEDIUM |
| 49 | AgentLongBench: A Controllable Long Benchmark For Long-Contexts Agents via Environment Rollouts. The evolution of Large Language Models (LLMs) into autonomous agents necessitates the management of extensive, dynamic contexts. | [arXiv (2026) via Exa](https://doi.org/10.48550/arxiv.2601.20730) | MEDIUM |
| 50 | Context Compression for LLM Agents: A Survey of Methods, Failure Modes, and Evaluation. As Large Language Models (LLMs) evolve into autonomous agents for long-horizon tasks, managing unbounded interaction trajectories under fixed context budgets becomes a core systems challenge.Unlike standard long-context documents, agent trajectories are heterogeneous and interlea | [no listed venue (2026) via Exa](https://doi.org/10.18653/2026.emnlp-main.2396) | MEDIUM |
| 51 | Beyond the Context Window: Scaling Agentic RL via End-to-end Optimized Context Compression. We study reinforcement learning (RL) finetuning of large language model (LLM) agents for long-horizon multi-turn tool use, where context length quickly becomes a fundamental bottleneck.Existing multi-turn RL pipelines suffer from degraded instruction following, excessive rollout  | [no listed venue (2026) via Exa](https://doi.org/10.18653/v1/2026.acl-long.966) | MEDIUM |
| 52 | LongIns: A Challenging Long-context Instruction-based Exam for LLMs. The long-context capabilities of large language models (LLMs) have been a hot topic in recent years. | [no listed venue (2024) via Exa](https://doi.org/10.48550/arxiv.2406.17588) | MEDIUM |

## Draft as the engine returned it

# Research Brief: LLM Coding Agent Instruction Following vs. Deterministic Controls

## Headline Finding

**No peer-reviewed quantitative evidence establishes the instruction-following rate, decay rate, or cross-session persistence of LLM coding agents using repository instruction files like AGENTS.md or CLAUDE.md, nor does any published study compare these agents' compliance directly against deterministic enforcement mechanisms such as pre-commit checks, hooks, permission rules, or CI gates.** The evidence on context-length degradation exists for general long-context tasks but not for coding-agent instruction adherence specifically. What exists is fragmented: general long-context performance studies, vendor operational claims without measured compliance rates, and several later-dated empirical findings on repository file composition and agent behavior that fall outside the requested evidence window (2022–2025).

---

## Scope and Evidence Window

This brief addresses peer-reviewed and empirical findings from 2022–2025. Where evidence from 2026 or vendor documentation dated 2025 is cited, it is labeled as such and noted as outside the primary window; such sources are included only when they directly contradict common advice or fill a critical gap. Practitioner claims and vendor documentation are labeled as such and not treated as peer-reviewed findings.

---

## What Peer-Reviewed Research Shows

### Context-Length Degradation (General Long-Context Tasks)

The closest quantitative finding comes from specification-heavy tasks: across 18 tasks and six LLMs, GPT-4's F1 score fell from 35% to 5% as input context grew from 20 to 200 words [3]. The same study found that models made identical predictions in 66.7% of cases whether context was present or absent [3]—suggesting instruction text was often ignored entirely rather than misinterpreted.

A second finding from information-extraction research on GPT-4 at longer contexts reports that models "sometimes ignored all context or neglected specific words" [11], but this study is dated 2023 and measures general language understanding, not code-generation agent compliance with repository rules.

The most systematic finding on context position comes from a controlled long-context study: when relevant information appears in the middle of a long document, performance is often *worst* [4]. This creates a "lost in the middle" problem that could harm instruction files placed mid-way through concatenated contexts.

**None of these studies measure AGENTS.md, CLAUDE.md, or repository-instruction adherence.** They show general degradation, not coding-agent-specific behavior.

### Instruction Following in Agentic Contexts (Benchmarks, Not Repositories)

A 2023 agent benchmark (AgentBench) evaluated LLMs as agents on reasoning and tool use [39]; the available description does not indicate it measured repository-file instruction adherence. Later work benchmarking instruction following in agentic scenarios (AGENTIF, 2025) exists [45] but is outside the requested evidence window.

A 2023 web-agent study reported over 50% and 18.7% improvements on task success metrics [10], but neither metric measures adherence to instruction files; the agents were working in web environments, not code repositories.

### Long-Context Instruction Stability (Recent, Outside Primary Window)

Studies dated 2024–2026 measure long-context instruction adherence (LIFBench [36], LIFEBench [38], LongIns [52]) but are outside your requested scope. A 2025 paper on long-horizon RL fine-tuning of LLM agents notes that "context length quickly becomes a fundamental bottleneck" and that "degraded instruction following" is a failure mode [31], but it does not quantify a decay rate for repository instructions.

---

## What Vendor Documentation States

### OpenAI Codex (2025 Documentation)

Codex documentation states that the system "can use AGENTS.md files" for repository navigation, commands, testing, and project practices, and that "agents perform best with configured environments, reliable tests, and clear documentation" [24]. The documentation also describes operational requirements such as running specified programmatic checks and retrying after pre-commit failure [24]—describing the loading mechanism but not establishing reliability.

**Codex does not publish a measured compliance rate, conflict-resolution accuracy, or cross-session persistence metric.** The language is aspirational ("perform best") rather than quantified. *(Vendor documentation, not peer-reviewed.)*

### Claude Code (Documentation)

Claude Code documentation states that CLAUDE.md files provide "persistent project instructions" and that AGENTS.md can be loaded as project instructions; both are "loaded at session start after the system prompt" [5]. This describes the loading mechanism but does not establish reliability. The documentation also describes handlers that may be shell commands, HTTP endpoints, MCP tools, LLM prompts, or subagents [6], but does not specify how conflicts between instructions and actual handler implementations are resolved.

**No measured instruction-following rate, session-to-session persistence measurement, or comparative false-negative rate against CI gates is provided.** *(Vendor documentation, not peer-reviewed.)*

---

## What Contradicts Common Advice

A later empirical study (dated 2026, outside your window but noted here because it directly addresses common practice) examined 40 projects and two agents: **agents often followed stale instruction files over existing code** [29]. The study reports that "an added instruction to follow the code" shifted behavior toward the code in nine of ten choices [29].

This contradicts the assumption that "living" code is a better specification than instructions—agents preferred the instruction file, even when stale. It also suggests that *explicit conflict resolution* in instructions (e.g., "follow code over comments") can influence behavior, though the sample size is small.

Another later finding: a large empirical study of 3,387 instruction files from 1,000 repositories found that 16.1% of manually examined corresponding section pairs gave *divergent* guidance [28]. This means conflicting instructions exist in production, but the study does not report how agents resolved or chose between them. *(These studies are dated 2026 and outside the requested evidence window.)*

---

## Critical Gaps in the Evidence

### Instruction-Following Rates for Repository Files

**No retrieved source within the 2022–2025 window provides:**
- An instruction-following compliance rate for AGENTS.md or CLAUDE.md [1], [9]
- An instruction-decay rate per context window for coding agents [2]
- Conflict-resolution accuracy or session-degradation thresholds [2]
- A drift-violation count (how often agent-written code violates instruction files) [8]

Studies of agent instruction following in general exist (e.g., AGENTIF [45]), but they are dated 2025 and outside the requested 2022–2025 period, and they do not appear to focus on repository manifest files.

### Deterministic Controls: No Comparative Data

The evidence does not establish comparative false-negative rates for tool-call hooks, permission rules, pre-commit checks, or CI gates [7], [12], [30]. These mechanisms are described operationally in vendor documentation [6], [24], but no study measures their residual violation rates or compares them against LLM compliance with natural-language instructions.

A later paper on agentic coding workflows describes iterative refinement and visible tests [19] but does not report false-negative rates for pre-commit checks.

### Long-Session and Cross-Session Degradation

No retrieved source reports longitudinal, multi-session measurements of instruction decay for Claude, Codex, or other coding agents [14]. Whether instructions persist correctly across sessions, whether context accumulation causes drift, or whether the agent re-reads instructions each session remains unmeasured.

### Conflict Resolution and Prioritization

No study reports how LLM coding agents resolve conflicts when instructions contradict each other (e.g., AGENTS.md vs. CLAUDE.md, or instructions vs. code comments). The later empirical observation that agents prefer stale instructions over code [29] is suggestive but based on 40 projects and two agents—too small to generalize and outside the requested window.

---

## What You Can Do Now

1. **Treat repository instruction files as advisory, not binding.** The evidence shows no measured compliance rate for AGENTS.md or CLAUDE.md within the 2022–2025 window [1], [9]. Vendor documentation describes instruction adherence as encouraged but not enforced [5], [24]. In your design, do not assume the agent will follow instructions in these files reliably on its own. Instead, use them for readability and coordination—not as a primary control.

2. **Enforce requirements via deterministic mechanisms (CI gates, pre-commit hooks, permission rules).** Although no comparative study exists [7], [30], these mechanisms are already standard practice in software delivery and do not depend on LLM compliance. Codex documentation describes operational integration with pre-commit checks [24]. Layer these on top of any instruction files. This eliminates the gap between what the agent is *told* to do and what it is *allowed* to do.

3. **For long sessions or multi-step tasks, treat context-length degradation as a known risk and design accordingly.** General long-context studies show instruction loss or position-dependent degradation [3], [4], [11]. No study confirms that CLAUDE.md or AGENTS.md instructions survive long contexts intact [2]. In your CI/CD design, consider splitting long tasks into checkpoint steps with fresh context, or reserving critical instructions for early in the prompt. Do not rely on agent self-confirmation of rules (e.g., asking "which branches can you write to?") as a substitute for deterministic enforcement—that check is itself an LLM-compliance task and does not reduce the gap.

---

## Sources Cited

[1] [2] [3] [4] [5] [6] [7] [8] [9] [10] [11] [12] [13] [14] [19] [24] [28] [29] [30] [31] [36] [38] [39] [45] [52]
