# Research Gate run 192869

**Decision it informs:** how to cut CI queue wait and lead time on Boldwright's self-hosted runners (GCP bw-gcp, Client A Azure Container Apps Jobs): merge-queue batching, ephemeral runner autoscaling, fail-fast staging with test-impact selection.
**What the PR did with it:** ci-kit #116 splits ci.yml into fast and heavy runner classes, both defaulting to bw-gcp, so light gate jobs can later move to a warm pool without moving test suites. The run found peer-reviewed support for batching's resource savings [1], [2], but no measurement of ephemeral-runner cold start [6] and no study of the three techniques together [7].

**Measured locally instead (not from this run):** queue wait per job on bw-gcp, 470 to 547 s median on 2026-11-19, from the Actions jobs API.

- Workflow `wo0t4maMQk4wTEVR` (Research Gate v2), execution **192869**, 2026-11-19 20:02 UTC
- Verdict **APPROVED**, confidence HIGH, panel approval 75, cost $0.04153, not revised
- Engine integrity: ok, parse_error false, citation check aligned (20 of 20 figures supported)
- Evidence: 30 items, 18 HIGH. The first 12 (the search evidence the draft cites) are in `192869.evidence.json`. Items 13 to 30 are scholar-index entries cited by title only, mostly off topic, and are left out.

## Question as asked

What peer-reviewed software engineering evidence supports merge-queue batching, ephemeral containerized self-hosted runner autoscaling, and fail-fast staged gating with test-impact selection for reducing CI/CD queue wait and lead time, and what evidence contradicts these approaches or is weak or absent regarding cold-start overhead, flaky-test amplification, or escaped defects? Include findings that contradict common advice. Say plainly where the evidence is weak, contested, or absent.

## Question as researched (neutral and scholarly framing)

What does peer-reviewed and empirical software engineering research show, across study designs and sample sizes, about the effects of merge-queue batching, ephemeral containerized self-hosted runner autoscaling, and fail-fast staged gating with test-impact selection on CI/CD queue wait time and pipeline lead time, and what findings contradict these approaches or show weak, contested, or absent evidence regarding cold-start overhead, flaky-test amplification, and escaped defects? Include findings that contradict common advice, and state plainly where evidence is weak, contested, or absent. Follow with official documentation, then practitioner sources labeled as such.

## What the evidence says (paraphrased, item numbers are evidence positions)

- Batching: constant batching with batch size 4 used up to 72% fewer machines at the same mean feedback time, and dynamic batching up to 91% fewer, over 276 million test outcomes [1]. SubmitQueue reports 53% lower CI resource usage and 37% lower P95 waiting times, with no sample size given (arXiv preprint) [2].
- Timeouts: across 105,663 CI builds, timeout builds ran a median 19.7 minutes against 3.4 minutes [3].
- Contradicts common advice: adopting CI did not reliably shorten merged-PR delivery (450 survey responses, 73 software projects) [4], and a replication found small effects and flagged confounding with project age [5].
- Official: a job with no matching runner stays queued and can time out after 24 hours [9]. An assigned runner that does not pick up a job within 60 seconds is re-queued [11]. ARC docs promise no cold-start figure [10].
- Weak or absent: no study measures cold-start seconds, flaky-test amplification or escaped defects [6], [8], and none tests the three techniques together [7].
- The items on cold start, the combined comparison and quality effects are the search step's notes, not sources [6], [7], [8].

## Panel and engine flags

- [table_fidelity] Item 2 is an arXiv preprint of unconfirmed peer-review status, and the secondary items 19, 20, 23, 27, 28 and 29 are cited without their source type.
- [retrieval_notes] The draft cites 6, 7 and 12, which are notes written by the search step, not sources.
