# Research Gate 192295: which copy and video checks should hard-fail a publishing pipeline

**Decision it informs:** media-gate and copy-lint (2026-11-19): what blocks, what is ratcheted, and why copy rules are calibrated on approved examples.
**Run:** n8n execution 192295, 2026-11-19 19:23Z, verdict FLAGGED, confidence MEDIUM, panel 100% after one revision, USD 0.05.

## Question as researched
What do peer-reviewed and empirical studies (noting design and sample size), official standards documents, and practitioner sources show about automated quality checks for marketing copy, social posts, and short-form video in a CI or publishing pipeline, covering: (1) word- and phrase-denylist detection of LLM-typical vocabulary and stylistic markers (e.g. 'delve', em-dash frequency) and readability-grade formulas, including measured false-positive rates on confirmed human-written text; (2) LLM-as-judge rubrics for specificity and brand-voice alignment, including run-to-run and cross-model agreement rates; (3) official integrated loudness targets (LUFS) and true-peak limits per platform (EBU R128, ITU-R BS.1770, YouTube, Meta, TikTok), minimum frame-rate requirements, and automated detection of black frames, frozen frames, and caption-synchronisation errors via tools such as ffmpeg — with findings that contradict common advice, and explicit statements where evidence is weak, contested, or absent, and with practitioner sources labelled as such?

## Evidence (the run's items, numbered as in the run)
| [n] | Confidence | Source | Claim | URL |
|---|---|---|---|---|
| [1] | HIGH | European Broadcasting Union, R 128 | EBU R 128 specifies programme loudness normalisation at −23.0 LUFS and a maximum true-peak level of −1 dBTP for linear audio, measured with an ITU-R BS.1770-compliant meter. It gives a measurement tolerance of ±0.3 dB for signals limited to 20 kHz. | https://tech.ebu.ch/files/live/sites/tech/files/shared/r/r128.pdf |
| [2] | HIGH | European Broadcasting Union, R 128 Supplement 1 | EBU R 128 Supplement 1 applies to short-form content and specifies −23.0 LUFS programme loudness, a maximum short-term loudness of −18.0 LUFS, and a maximum true peak of −1 dBTP. | https://tech.ebu.ch/docs/r/r128s1.pdf |
| [4] | HIGH | ACM CHI 2024, captioning practices on TikTok | A 2024 peer-reviewed TikTok study analyzed 300 open-captioned TikToks and interviewed nine caption users; it found that current user-generated captioning facilitates access but that a social-video-specific captioning standard could improve quality. | https://dl.acm.org/doi/pdf/10.1145/3613904.3642177 |
| [5] | MEDIUM | Generative Media Skills (practitioner) | The retrieved evidence does not establish an official public loudness target or true-peak limit for YouTube, Meta, or TikTok uploads comparable to EBU R 128; an available practitioner summary explicitly notes that YouTube’s upload-help material lists audio bitrates but not a public loudness target. | https://github.com/calesthio/generative-media-skills/blob/main/skills/production/audio-craft/audio-mixing-mastering/SKILL.md |
| [6] | HIGH | Retrieved source set (a retrieval note, not a source) | The retrieved sources provide no measured false-positive rate for denylist detectors targeting LLM-typical words, em-dash frequency, or other stylistic markers on confirmed human-written text. | https://tech.ebu.ch/publications/r128 |
| [7] | HIGH | Retrieved source set (a retrieval note, not a source) | The retrieved sources provide no empirical run-to-run agreement percentage or cross-model agreement percentage for LLM-as-judge evaluations of specificity or brand-voice alignment. | https://tech.ebu.ch/docs/r/r128s1v2_0.pdf |

## What the sources support
- The true-peak ceiling of −1 dBTP is an official standard [1] [2]: media-gate blocks above it.
- No public platform loudness target was found [5]. The default loudness target is therefore Thor's house choice, so loudness is ratcheted, not blocked.
- Caption quality varies and no sync standard exists [4]: caption drift is measured and ratcheted.
- No false-positive rate exists for word denylists [6] and no agreement figure for LLM judges [7]: so copy rules are calibrated on our own approved examples, and a rule that fires on them is switched off.

## What we built from it
- media-gate hard fails: wrong frame for the channel, no audio or only silence, true peak above −1 dBTP. Everything else ratchets.
- copy-lint: counts only, ratcheted; calibrated on approved examples (max 5% false positives, our choice); feedback cases marked caught must stay caught.
