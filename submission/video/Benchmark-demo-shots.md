# Benchmark demo shot list

| Shot | Narration | Screens | Time |
|---|---|---|---|
| EkaYantra · Parva Chhatrola | Welcome to EkaYantra. I'm Parva Chhatrola. I built this visual task factory to test what vision models can actually read from an image. | EkaYantra · workspace | 00:00–00:11 |
| Generate and reproduce | This benchmark is generated from saved settings. Running the same configuration again regenerates every task, and all sixteen clean images and all sixteen task records match. | Controlled Network Benchmark · Reproducibility → Regenerating from the saved seed → Result of this check | 00:11–00:24 |
| One complete task | The model sees only this diagram and this question. EkaYantra uses two independent implementations, a NetworkX solver and a separate breadth first search, to check the expected answer. | Task evidence · clean model input → Task evidence · answer hidden → Verified answer and proof → Both solvers agree | 00:24–00:37 |
| Two failed links, two outcomes | Both of these diagrams show a failed link. Only one actually disconnects the server. On the left, no route remains. On the right, a backup path still reaches Server B. | Essential link failure beside surviving backup → Reveal proof → Proof revealed | 00:37–00:49 |
| Real saved model replies | On the surviving backup diagram, Mistral and Qwen answered yes, which is correct. The current Nemotron run answered no. The grader marks it incorrect, because routers two, five and six still connect A to B. | Model replies on the same clean image | 00:49–01:03 |
| Shared coverage | On the fifteen diagrams both Mistral and Qwen answered, each got all fifteen right. Mistral also answered the sixteenth. Always answering yes would score twelve of sixteen. | Comparison on shared frozen inputs | 01:03–01:15 |
| Hand the evidence to the judge | The judge package includes the images, the verified answers, the model replies, and the evidence needed to check them. It opens offline, and the verifier recomputes every grade. | Download judge package → Package downloaded → Offline review.html → Offline · one task end to end → Offline · proof revealed → Offline verifier output | 01:15–01:30 |
| EkaYantra · Parva Chhatrola | The same factory also covers twenty image families, evaluated in separate studies. I'm Parva Chhatrola, and this is EkaYantra. | Create experiment · image families | 01:30–01:41 |
