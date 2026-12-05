# EkaYantra — Can AI follow the evidence?

EkaYantra generates visual questions, checks the answers independently, and records how a vision model responds.

## The problem and its practical impact

Our primary image family is network diagrams. During an infrastructure incident, an engineer needs to know whether a service remains reachable after a link fails. A diagram can contain a failure and still have a working backup route. Reading a failure symbol alone cannot answer the question.

A false Yes can hide an outage. A false No can cause unnecessary escalation or repair. We test whether a model can follow the visible connections and distinguish those two situations.

## The solution

A programmatic generator builds the network, its question and a clean PNG. NetworkX determines reachability using active links. A separately implemented BFS traverses the saved graph to check that answer. The batch is rejected if the two disagree. Layout and rendered-pixel checks verify labels, link marks and separation from answer overlays.

The evaluator sends the clean image and question to the selected vision model. It saves the raw reply, grade, model ID, usage when provided and input provenance. The answer key and proof are kept for grading and human review.

## Why the images need visual understanding

Each question asks whether Computer A can reach Server B using active links. The question supplies no edges. The diagram supplies the topology, node labels and link states. Active solid links work in both directions and dashed failed links cannot be used. These visible conventions are embedded in the task.

## Controlled visual variation

Each of four sets contains the same devices and question in four conditions.

- Original network with a working route. Answer Yes.
- Same network with a different layout. Answer Yes.
- Original positions with one essential link failed. Answer No.
- Original positions with a different failed link and a surviving backup. Answer Yes.

The 16 images therefore contain twelve Yes and four No answers. Always answering Yes gets 75% overall. The eight failure images contain four Yes and four No answers, which exposes that shortcut. Paired scores require the original and its variant both to be correct.

## What the real evaluations show

The completed ten-task hosted pilot saved GPT-4o mini at 7/10 and Gemini 2.5 Flash-Lite at 6/10. The completed local controlled runs saved Qwen3-VL-2B at 13/16 and SmolVLM-500M at 12/16. Saved partial or unscorable runs remain visible with their coverage.

SmolVLM's completed run got 0/4 essential failures and 4/4 surviving-backup cases correct, despite its 75% overall accuracy. Qwen got 2/4 essential failures and 3/4 surviving-backup cases correct. Both passed all four original/rearranged pairs. This identifies a concrete weakness in distinguishing real disconnection from a failure with a surviving route on these diagrams.

These figures are tied to the exact tasks and protocols in results.json and requirement-evidence.json. The hosted pilot predates per-response image hashes and exact prompt-setting records. It offers historical model replies with limited retrospective provenance.

Whether these models meet the organizer's frontier-model expectation remains to be confirmed. EkaYantra already supports configured hosted vision models, with deliberate request plans and the existing zero-price restriction.

## Investigating mistakes

Judges can inspect the exact clean image, raw response, answer and proof. The judge challenge asks visitors to distinguish an essential failure from a surviving backup, then shows how saved real models answered those two Yes/No questions.

Blind vs. Sighted compares a real diagram with a same-size blank image using identical prompts and settings. Show Me the Route checks every hop in a model's claimed path. The image-hidden demonstration uses labeled fixtures. The route check includes saved real replies from local Qwen.

## Reproduce and review

Start with review.html in the extracted evidence package. Reveal the proofs or select Try the judge’s challenge. It works without a backend, credentials or networking.

From the source project, run the documented backend and frontend commands in README.md. Open Method or Problem & evidence to inspect the application, audit and measured results.

Use the included Python verifier to recompute scores and verify images. The requirement audit checks deterministic regeneration of the primary benchmark in addition to the saved answer keys and clean renders.

## A 60-second judge demonstration

Open Problem & evidence and point to the actual disconnection column. Start Judge’s Challenge and reveal the surviving backup path. Show the same missed-disconnection pattern on the holdout. Open the saved Qwen route example, compare its Yes verdict with the dashed proposed hop from Router 8 to Router 6, then reveal the verified route. The extracted ZIP provides each view without provider credentials.

### Stronger evaluation and held-out replication

The new hosted comparison fixed the same 16 input images and exact prompt text for NVIDIA Nemotron 3.5 Super VL and Gemma 4 31B. Nemotron received the full set and Gemma was attempted on its first diagram. Both were pinned to their free model IDs with a zero-price ceiling. The output ceiling was 8,192 tokens. Nemotron also received its provider-supported reasoning-off setting. Nemotron answered 7/15 graded cases correctly, with 16 attempted and one unscorable. It got 1/4 actual disconnections and 2/4 backup failures right. Gemma returned HTTP 429 on its first request. The batch stopped immediately. Its result has one failed request, 15 unsent and zero graded. This supplies a complete current Nemotron run and a recorded attempt for Gemma. Direct Google AI Studio also rejected its first Gemma request with HTTP 403. The matched hosted comparison now uses Qwen 3.8 27B on Groq alongside Nemotron.

Groq Qwen gave 15/15 correct graded replies. It detected 4/4 actual disconnections and gave a correct Yes on 4/4 surviving backups. One request was interrupted and its provider outcome is unknown. Across the 14/16 diagrams where both hosted models gave scorable responses to the same prompt and image, Qwen answered 14 correctly and Nemotron answered 7 correctly. The comparison preserves each provider's request settings and the interrupted case.

An earlier Nemotron run on the same input images had 13/14 correct graded answers, with two unscorable. The earlier run used the stored question alone, a 1,024-token ceiling and default reasoning. The difference between the runs does not identify the effect of any one change. Both runs are available for inspection.

The 16-diagram holdout was frozen before inference and uses four topologies absent from the primary benchmark. Local Qwen scored 12/16, detected 2/4 disconnections and recognized 2/4 surviving backups. On the original benchmark, the same model and local answer settings scored 13/16, 2/4 and 3/4. SmolVLM repeated its 12/16 overall score on the holdout, missing all four actual disconnections and getting all four surviving backups right on each set. The result repeats on these two frozen sets.

The real Qwen route check used all eight failed-link diagrams in the primary set. It got 5/8 verdicts right. Two of its three correct Yes verdicts included valid routes. The third proposed Router 8 to Router 6, a hop absent from the diagram. The proof displays the working route and the model overlay marks the invented hop. The route parser was updated to read a separately written arrow path after the leading verdict. The saved raw replies and earlier grades were preserved and the replies were rescored without new requests.

The public challenge describes frontier multimodal models without naming accepted IDs. NVIDIA documents Nemotron 3.5 Super VL as a 120B open multimodal model. Google DeepMind documents the Gemma 4 model family. Organizer acceptance of the selected models still needs confirmation.

- [Innodata challenge](https://hack2skill.com/event/innodata/?sectionid=6aee108b9be15aea67016065)
- [NVIDIA model description](https://developer.nvidia.com/blog/nvidia-nemotron-3-5-super-vl-powers-specialized-agents-with-multimodal-reasoning)
- [Google DeepMind Gemma 4](https://deepmind.google/models/gemma/gemma-4/)
