# Research Gate 72182: JIT runner labels and job matching (2026-10-31)

Verdict: APPROVED, HIGH confidence, 100% panel approval (revised once). n8n execution 72182, workflow wo0t4maMQk4wTEVR.

## Question as researched
What does peer-reviewed and empirical research show about how GitHub Actions just-in-time self-hosted runners created via the generate-jitconfig REST endpoint receive their labels (which labels are assigned and whether defaults such as self-hosted, OS, or architecture labels are added automatically), and how does GitHub's job-routing engine match a queued job's runs-on label set to such runners? Prioritise official GitHub documentation, then practitioner sources labeled as such. Report findings that contradict common advice, and state plainly where evidence is weak, contested, or absent.

The run's evidence items are saved next to this record in run order. The findings below cite the first five.

## Findings (official GitHub documentation)
- [1][3] generate-jitconfig takes a `labels` array of 1 to 100 labels to add to the runner. The documented example sends `self-hosted`, `X64`, `macOS` and `no-gpu` itself rather than relying on defaults.
- [2] `self-hosted` is documented as a default label for runners set up with `config.sh` (suppressed by `--no-default-labels`). The docs do not say generate-jitconfig adds it when omitted.
- [4] A job whose `runs-on` is a label array runs only on a runner carrying all of those labels.
- [5] With runner group plus labels, the runner must satisfy both.

## Where evidence is weak or absent
- No peer-reviewed study covers JIT label assignment or routing; the papers retrieved address runner security and CI generally.
- The docs do not state what happens when `self-hosted` is omitted. Our own evidence closes that: on 2026-10-31 runner gha-124419822100 registered with bw-gcp, linux, x64 only, listened for 2 hours, and never received ci-kit 21's job, which asks for self-hosted.

## Decision
Send every label the job asks for, `self-hosted` included (n8n-platform PR 80).

## Sources
- GitHub Docs, REST API endpoints for self-hosted runners: https://docs.github.com/en/rest/actions/self-hosted-runners
- GitHub Docs, Choosing the runner for a job: https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job
- GitHub Docs, Workflow syntax: https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
