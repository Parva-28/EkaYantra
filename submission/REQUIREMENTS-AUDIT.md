# Strict audit against the supplied hackathon screenshots

The primary submission is the Controlled Network Benchmark. Its chosen image family is network diagrams. Its visual-understanding problem is active-link reachability during link failure. Other families are extensions.

## Every requirement in the supplied problem statement

| Requirement from the screenshots | Evidence and status |
|---|---|
| Choose an image family and a visual-understanding problem with meaningful practical impact | Implemented. Network diagrams and service reachability during an infrastructure incident. Problem & evidence explains the application and consequences. |
| Build an automated pipeline generating synthetic images | Verified. The network graph generator and PNG renderer produce reproducible diagrams from configuration and a seed. The audit regenerated the primary study and matched all 16 clean hashes. |
| Generate questions about those images | Implemented. The question builder uses source/destination device labels and the active-link convention. The question requires tracing visible links. |
| Generate verifiable reference answers | Verified. NetworkX and separate BFS agreed with all 58 saved reference answers across the audited controlled experiments and hosted pilot. |
| Explain the application the chosen problem supports | Added to the website, README and problem brief. The application is incident triage and checking whether a service remains reachable after a failed link. |
| Explain why errors matter | Added. A false Yes can hide a disconnection. A false No can cause unnecessary escalation or repair. |
| Explain how synthetic examples represent the application's visual challenges | Added. Related diagrams isolate layout change, a critical failed link, and a failure with a surviving backup. Visible status and connectivity determine the answer. |
| Teams choose image family, application domain and generation approach | The submission states all three explicitly. It uses programmatic graphs and raster rendering. |
| Each task requires visual understanding | Verified for the network study. The question alone does not include edges or the answer. The visible diagram determines connectivity. The frozen failure subset has four Yes and four No tasks. |
| Provide sufficient image evidence to answer | Verified using diagram bounds, label and edge pixel checks, clean-image reconstruction and original graph data. Device names, status legend and links are visible. Model inputs contain no proof overlay. |
| Include a reliable method for checking the answer | Verified with two separately implemented graph algorithms, saved hashes and offline grading. |
| Explain how references are established independently of the evaluated model | Added to Problem & evidence and the brief. The image generator supplies graph data to deterministic solvers. Model replies do not establish the key. |
| Use the generated tasks to evaluate frontier multimodal models | Partially evidenced. Completed hosted GPT-4o mini and Gemini 2.5 Flash-Lite runs exist on the same ten task IDs. The current NVIDIA Nemotron 3.5 Super VL run attempted all 16 frozen diagrams under a zero-price ceiling. Gemma 4 31B returned HTTP 429 on its first request. The organizer’s public rules name no accepted model IDs. The matched Groq Qwen and Nemotron comparison covers 14 of 16 diagrams with identical PNG hashes and prompt text. Full jointly graded coverage and eligibility confirmation remain open. |
| Investigate strengths and weaknesses | Implemented with raw responses, individual mistakes, the eight-failed-link breakdown, paired scores, proofs and coverage. Blind vs. Sighted has labeled fixtures. Show Me the Route also includes a real eight-diagram Qwen run, including a correct Yes with an invented hop. |
| A system generating visual tasks and verifying how accurately AI understands images | Implemented through the website and offline judge package. Correct, incorrect, unscorable, failed and missing are visible. |
| Pipeline generating synthetic images and visual questions | Verified above. |
| Verified answers to evaluate model responses | Verified above. |
| Testing framework revealing where multimodal AI succeeds or struggles | Implemented and supported by saved real model replies. Model failure explanations remain hypotheses when internal reasoning is unavailable. |
| Example of a known-value chart with tallest-bar grading | Available as an extension through Bar & pie charts → category comparison. Custom monthly charts also support highest, lowest and largest increase with independent decimal calculations. |
| Ideal audience | The explanation targets AI builders and judges and supplies a direct challenge, raw evidence and reproducible offline scores. The audience text is descriptive, not an extra deliverable rule. |

## Weighted evaluation criteria

| Criterion | Published weight | Evidence |
|---|---:|---|
| Working Implementation | 25% | Website generation, persistence, evaluation, task inspection, imports, challenge, offline review and verifier. |
| Accuracy & Validation | 25% | NetworkX + independent BFS, rendered-image checks, repeated generation hashes, grade recomputation and tamper detection. This criterion concerns reference reliability and measured evaluation quality. A model's wrong answers are preserved. |
| Meaningful Variation | 20% | Four related variants per set, different topologies and failed links across seeds, four balanced failure pairs. An always-Yes model gets 12/16 overall and 4/8 on the failed-link subset. |
| Originality & Engineering | 15% | Controlled interventions, human challenge, hidden-image protocol, route validation, saved attempt provenance, explicit resume and offline packages. |
| Practical Impact & Clarity | 15% | One primary application with concrete error consequences, visible assumptions, plain-language proof and a short judge demo. |

The weights sum to 100%. These are organizer weights, not predicted scores for EkaYantra.

## Verification and limitations

An AI reviewer traced all 16 shuffled clean hosted diagrams before opening the individual keys. All 16 decisions agreed, and all 12 Yes routes were checked hop by hop. The reviewer knew the study design and aggregate findings. The original responses are in `evidence/hosted-controlled/visual-readback.json` in the submission ZIP. A new human reviewer can use the standalone `independent-review.html`. Human review is pending.

The audit command is python -m backend.submission_audit from the project directory using backend/.venv. It checks the 16-diagram local benchmark, the 16-diagram unseen local holdout, the ten-task hosted pilot and the 16-diagram hosted controlled benchmark. Current output lives in requirement-evidence.json.

The hosted pilot retains task IDs and raw replies but predates per-response input hashes and exact prompt-setting provenance. Its saved clean files can be verified against the task records, but historical transport cannot be reconstructed completely. The current controlled benchmark and investigation protocols preserve stronger per-response provenance.

The study simplifies traffic forwarding. It evaluates visible active-link connectivity. It does not model real routing policies, permissions, capacity or latency in the primary reachability task. Its small samples support conclusions about these diagrams.

Remaining requirement-related action is confirmation of which models the organizer accepts as frontier multimodal models, or an authorized run on an accepted model with sufficient access. No new paid requests are authorized by this audit. The screenshots provide no upload-size limit, mandatory video duration, model allowlist or submission file naming rule, so those are not represented as fulfilled requirements.
