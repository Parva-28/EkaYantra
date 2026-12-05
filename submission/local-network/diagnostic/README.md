# Development checks

These four diagrams are outside the frozen benchmark. The first two share one single route. The last two share a topology with a backup route. Each model receives two fresh requests per image. One asks whether R1 to R2 is active and the other asks whether Computer A can reach Server B. Both requests end with ?Answer with one word, Yes or No.?

| Image | R1 to R2 active | A can reach B |
| --- | --- | --- |
| development-1.png | Yes | Yes |
| development-2.png | No | No |
| development-3.png | No | Yes |
| development-4.png | Yes | No |

The renderer includes its standard reachability heading even for the link-state probe. The direct question names the two endpoint labels. Each model JSON records the exact text, clean PNG hash, reply, grade, and elapsed seconds. The outgoing request hook decoded each data URL and checked it against the saved 1100 ? 650 PNG. The clean-render check inspected node labels, link marks, and absence of proof pixels. NetworkX and the independent BFS agreed on all four route answers. These checks cover the input to the server. The vision encoder performs its own internal processing.

The frozen 16-diagram comparison uses the original questions unchanged. Results for these development questions should be read separately.
