import {
  DifficultyLevel,
  ExperimentRecord,
  ImageFamilyId,
  ImageFamilyOption,
  QuestionType,
  VisualTask,
} from "@/types/ekayantra";

export const IMAGE_FAMILIES: ImageFamilyOption[] = [
  {
    id: "network-diagrams",
    label: "Network diagrams",
    description:
      "Reachability, failover, cut links, minimum latency, and directed minimum cuts.",
    available: true,
    statusLabel: "Available",
    modelSummary:
      "NetworkX answers are checked by an independent BFS or Dijkstra implementation. Directed minimum-cut tasks use arrows to show link direction.",
  },
  {
    id: "financial-charts",
    label: "Financial charts",
    description:
      "Programmatic line and candlestick charts with trend, threshold, comparison, and OHLC checks.",
    available: true,
    statusLabel: "Available",
    modelSummary:
      "Programmatic 0–100 scale charts with strict visual margins from target lines and peaks. Chart evaluator answers are checked by an independent margin & value verifier.",
  },
  {
    id: "object-scenes",
    label: "Object scenes",
    description:
      "Controlled spatial layouts for object counting, z-order occlusion, and relative-position checks.",
    available: true,
    statusLabel: "Available",
    modelSummary:
      "Controlled 2D geometric scenes with unique color/shape labels or exact counts and enforced spatial margins. Geometry engine answers are checked by an independent z-order and margin verifier.",
  },
  {
    id: "bar-pie-charts",
    label: "Bar & pie charts",
    description:
      "Vertical bar charts and pie wedges for height ranking, range differences, and share comparison.",
    available: true,
    statusLabel: "Available",
    modelSummary:
      "Programmatic bar and pie charts with >= 10-unit bar margins and >= 12% wedge-share margins, verified independently by aggregate & margin checks.",
  },
  {
    id: "table-grids",
    label: "Tables & schedules",
    description:
      "Structured data tables and room schedules for cell lookup, row totals, and slot availability.",
    available: true,
    statusLabel: "Available",
    modelSummary:
      "Uniform bordered data matrices and availability schedules verified by independent row/column lookup and aggregation checkers.",
  },
  {
    id: "flowcharts",
    label: "Flowcharts & logic",
    description:
      "Directed decision trees and DAG pipelines for rule tracing and path-count checks.",
    available: true,
    statusLabel: "Available",
    modelSummary:
      "Directed flowcharts with clear threshold margins and crossing-free layered DAGs verified by NetworkX and independent DFS/predicate traversal.",
  },
  { id: "house-blueprints", label: "House blueprints", description: "Compare clear internal widths on a residential plan.", available: true, statusLabel: "Available", modelSummary: "Deterministic technical sheets with a separately checked reference answer." },
  { id: "vehicle-blueprints", label: "Vehicle blueprints", description: "Identify the dimension that spans the two axles.", available: true, statusLabel: "Available", modelSummary: "Deterministic technical sheets with a separately checked reference answer." },
  { id: "circuit-schematics", label: "Circuit schematics", description: "Follow a connector pin to its resistor.", available: true, statusLabel: "Available", modelSummary: "Deterministic technical sheets with a separately checked reference answer." },
  { id: "cad-drawings", label: "Mechanical CAD drawings", description: "Find a hole by its printed diameter.", available: true, statusLabel: "Available", modelSummary: "Deterministic technical sheets with a separately checked reference answer." },
  { id: "inventory-reports", label: "Inventory reports", description: "Compare available quantities against stock minimums.", available: true, statusLabel: "Available", modelSummary: "Deterministic technical sheets with a separately checked reference answer." },
  { id: "earthquakes", label: "Earthquake seismograms", description: "Compare ground motion across time windows.", available: true, statusLabel: "Available", modelSummary: "Simulated waveform with a verified peak amplitude." },
  { id: "lab-reports", label: "Laboratory reports", description: "Is the potassium result Below, Within or Above the printed inclusive interval?", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "ecg-strips", label: "ECG rhythm strips", description: "How many R peaks lie between the two time markers? Answer with a number.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "chest-phantoms", label: "Chest X-ray phantoms", description: "Which image region contains the small round bright insert? Answer A or B.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "cold-chain", label: "Cold-chain logs", description: "Was the temperature above 8 C for at least 30 consecutive minutes? Answer Yes or No.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "air-stations", label: "Air-quality maps", description: "Which reporting station is in the highest category shown? Answer A, B or C.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "flood-maps", label: "Flood extent maps", description: "Which road crosses the mapped flood area? Answer A, B or C.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "water-reports", label: "Water-quality reports", description: "Which sample exceeds its printed limit? Answer A, B or C.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "inspection", label: "Assembly inspection", description: "Which socket is missing its fastener compared with the reference? Answer A, B or C.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "electricity", label: "Electricity demand", description: "At which hour does demand first exceed capacity? Answer with the hour as a number.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "solar-thermal", label: "Solar thermal panels", description: "Which panel has the highest measured surface temperature? Answer A, B or C.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  { id: "access-plans", label: "Accessible floor plans", description: "Is there a step-free route from Entry to Exit with every door at least 90 cm wide? Answer Yes or No.", available: true, statusLabel: "Available", modelSummary: "Synthetic observations with independently checked answers." },
  {
    id: "river-gauges", label: "River water levels", available: true, statusLabel: "Available",
    description: "Read a synthetic river gauge against its station threshold.",
    modelSummary: "Verified against station data and the waterline in the saved image.",
  },
  {
    id: "geometry-grids",
    label: "Grids & geometry",
    description:
      "2D tile mazes, unit-square area regions, and vertical mirror-symmetry matrices.",
    available: true,
    statusLabel: "Available",
    modelSummary:
      "4-connected grid topologies, unit-area polyominoes, and mirror-symmetric matrices checked by NetworkX and independent BFS/symmetry verifiers.",
  },
];

export const FAMILY_QUESTION_TYPES: Record<ImageFamilyId, QuestionType[]> = {
  "network-diagrams": [
    "reachability",
    "failover-route",
    "disconnecting-link",
    "shortest-route",
    "minimum-cut",
  ],
  "financial-charts": ["trend", "threshold", "comparison", "candlestick"],
  "object-scenes": ["counting", "occlusion", "relative-position"],
  "bar-pie-charts": ["bar-comparison", "bar-difference", "pie-share"],
  "table-grids": ["cell-lookup", "row-aggregate", "schedule-free"],
  flowcharts: ["decision-trace", "branch-count"],
  "earthquakes": ["quake-window"],
  "lab-reports": ["lab-range"],
  "ecg-strips": ["ecg-count"],
  "chest-phantoms": ["phantom-region"],
  "cold-chain": ["cold-duration"],
  "air-stations": ["air-highest"],
  "flood-maps": ["flood-road"],
  "water-reports": ["water-limit"],
  "inspection": ["missing-part"],
  "electricity": ["first-overload"],
  "solar-thermal": ["hottest-panel"],
  "access-plans": ["access-route"],
  "river-gauges": ["water-threshold"],
  "house-blueprints": ["plan-width"],
  "vehicle-blueprints": ["vehicle-wheelbase"],
  "circuit-schematics": ["circuit-trace"],
  "cad-drawings": ["cad-hole"],
  "inventory-reports": ["inventory-shortage"],
  "geometry-grids": ["grid-path", "grid-area", "grid-symmetry"],
};

export const QUESTION_TYPE_META: Record<
  QuestionType,
  { label: string; shortDescription: string }
> = {
  "highest-sales": { label: "Highest sales", shortDescription: "Find the period with the highest gross sales." },
  "lowest-sales": { label: "Lowest sales", shortDescription: "Find the period with the lowest gross sales." },
  "largest-increase": { label: "Largest increase", shortDescription: "Find the largest increase between displayed periods." },
  "described-scene": {
    label: "Describe a scene",
    shortDescription: "Generate a scene from a description and review the answer from its image.",
  },
  reachability: {
    label: "Reachability",
    shortDescription:
      "Tests whether a packet can travel from Computer A to Server B across active links.",
  },
  "failover-route": {
    label: "Route after link failure",
    shortDescription:
      "Tests whether an alternate active route still exists after a highlighted link goes down.",
  },
  "disconnecting-link": {
    label: "Disconnecting link",
    shortDescription:
      "Tests whether the model can identify the single active bridge link whose failure isolates Server B.",
  },
  "shortest-route": {
    label: "Shortest route (ms)",
    shortDescription:
      "Tests path selection by summing millisecond edge latencies to find the unique minimum-latency route.",
  },
  "minimum-cut": {
    label: "Directed minimum cut",
    shortDescription:
      "Counts the fewest active one-way links whose removal blocks all routes from Computer A to Server B.",
  },
  trend: {
    label: "Net trend direction",
    shortDescription:
      "Tests whether a financial series finishes clearly higher or lower between start and end periods.",
  },
  threshold: {
    label: "Threshold crossings",
    shortDescription:
      "Tests counting how many periods close strictly above a horizontal dashed target line.",
  },
  comparison: {
    label: "Peak series comparison",
    shortDescription:
      "Tests comparing two plotted series to determine which reached the higher peak value.",
  },
  candlestick: {
    label: "Candlestick sessions",
    shortDescription:
      "Tests reading OHLC candlestick bodies to count bullish (close > open) sessions.",
  },
  counting: {
    label: "Object counting",
    shortDescription:
      "Tests counting non-overlapping objects matching a specific color and geometric shape.",
  },
  occlusion: {
    label: "Occlusion layer order",
    shortDescription:
      "Tests identifying which overlapping object sits completely in front of all shapes it touches.",
  },
  "relative-position": {
    label: "Relative position",
    shortDescription:
      "Tests identifying the object positioned farthest left, right, top, or bottom with clear separation.",
  },
  "bar-comparison": {
    label: "Tallest bar ranking",
    shortDescription:
      "Tests comparing vertical bar heights across categories to find the highest value.",
  },
  "bar-difference": {
    label: "Bar range difference",
    shortDescription:
      "Tests reading max and min bar labels to compute the exact range difference.",
  },
  "pie-share": {
    label: "Largest pie share",
    shortDescription:
      "Tests judging pie wedge angles against the legend to identify the largest share.",
  },
  "cell-lookup": {
    label: "Table cell lookup",
    shortDescription:
      "Tests reading the intersection of a named row and column in a structured table.",
  },
  "row-aggregate": {
    label: "Highest row total",
    shortDescription:
      "Tests summing numeric columns per row to find the row with the highest total.",
  },
  "schedule-free": {
    label: "Open schedule slots",
    shortDescription:
      "Tests scanning a room timetable to count slots that are Open across all rooms.",
  },
  "decision-trace": {
    label: "Decision tree trace",
    shortDescription:
      "Tests following conditional Yes/No diamond branches from Start to a final outcome.",
  },
  "branch-count": {
    label: "Flowchart path count",
    shortDescription:
      "Tests counting distinct directed paths from Start to the Approved outcome box.",
  },
  "grid-path": {
    label: "Grid path reachability",
    shortDescription:
      "Tests 4-directional pathfinding from S to G around dark blocked wall tiles.",
  },
  "quake-window": { label: "Locate the strongest motion", shortDescription: "Which time window contains the largest absolute amplitude?" },
  "lab-range": { label: "Compare with the reference interval", shortDescription: "Is the potassium result Below, Within or Above the printed inclusive interval?" },
  "ecg-count": { label: "Count R peaks", shortDescription: "How many R peaks lie between the two time markers? Answer with a number." },
  "phantom-region": { label: "Locate the bright insert", shortDescription: "Which image region contains the small round bright insert? Answer A or B." },
  "cold-duration": { label: "Time above the temperature limit", shortDescription: "Was the temperature above 8 C for at least 30 consecutive minutes? Answer Yes or No." },
  "air-highest": { label: "Highest station category", shortDescription: "Which reporting station is in the highest category shown? Answer A, B or C." },
  "flood-road": { label: "Road crossing the flood area", shortDescription: "Which road crosses the mapped flood area? Answer A, B or C." },
  "water-limit": { label: "Find the sample over its limit", shortDescription: "Which sample exceeds its printed limit? Answer A, B or C." },
  "missing-part": { label: "Missing part", shortDescription: "Which socket is missing its fastener compared with the reference? Answer A, B or C." },
  "first-overload": { label: "First overload", shortDescription: "At which hour does demand first exceed capacity? Answer with the hour as a number." },
  "hottest-panel": { label: "Hottest panel", shortDescription: "Which panel has the highest measured surface temperature? Answer A, B or C." },
  "access-route": { label: "Find a step-free route", shortDescription: "Is there a step-free route from Entry to Exit with every door at least 90 cm wide? Answer Yes or No." },
  "plan-width": { label: "Widest room", shortDescription: "Compare clear internal widths on a residential plan." },
  "vehicle-wheelbase": { label: "Find the wheelbase", shortDescription: "Identify the dimension that spans the two axles." },
  "circuit-trace": { label: "Trace a connector pin", shortDescription: "Follow a connector pin to its resistor." },
  "cad-hole": { label: "Read a diameter callout", shortDescription: "Find a hole by its printed diameter." },
  "inventory-shortage": { label: "Largest stock shortage", shortDescription: "Compare available quantities against stock minimums." },
  "water-threshold": { label: "Threshold reached", shortDescription: "Does the water reach or exceed the marked level?" },
  "grid-area": {
    label: "Unit-square region area",
    shortDescription:
      "Tests counting shaded blue unit squares inside a contiguous 4-connected region.",
  },
  "grid-symmetry": {
    label: "Mirror symmetry completion",
    shortDescription:
      "Tests identifying the missing color at '?' to preserve vertical mirror symmetry.",
  },
};

export const DIFFICULTY_META: Record<
  DifficultyLevel,
  { label: string; description: string }
> = {
  easy: {
    label: "Easy",
    description: "Smaller layouts (6 network nodes, 5–6 chart periods, or 3–6 objects).",
  },
  medium: {
    label: "Medium",
    description: "Moderate complexity (9 nodes, 7–8 chart periods, or 4–9 objects).",
  },
  hard: {
    label: "Hard",
    description: "Larger layouts (12 nodes, 9–10 chart periods, or 5–12 objects).",
  },
};

export const SAMPLE_TASKS: VisualTask[] = [
  {
    id: "task-net-reach-01",
    title: "Office LAN to Backup Server",
    family: "network-diagrams",
    questionType: "reachability",
    difficulty: "easy",
    seed: "ek-1042-a",
    verificationStatus: "fixture",
    question: "Can Computer A reach Server B using only active connections?",
    referenceAnswer: "Yes",
    explanation:
      "Computer A has two active paths to Router R2 (via Switch S1 or via Router R1), and Router R2 connects directly to Server B.",
    diagram: {
      width: 640,
      height: 360,
      nodes: [
        { id: "comp-a", label: "Computer A", role: "workstation", x: 90, y: 180 },
        { id: "sw-1", label: "Switch S1", role: "switch", x: 245, y: 105 },
        { id: "r-1", label: "Router R1", role: "router", x: 245, y: 255 },
        { id: "r-2", label: "Router R2", role: "router", x: 405, y: 180 },
        { id: "srv-b", label: "Server B", role: "server", x: 550, y: 180 },
      ],
      edges: [
        { id: "e1", from: "comp-a", to: "sw-1", status: "active" },
        { id: "e2", from: "comp-a", to: "r-1", status: "active" },
        { id: "e3", from: "sw-1", to: "r-2", status: "active" },
        { id: "e4", from: "r-1", to: "r-2", status: "active" },
        { id: "e5", from: "r-2", to: "srv-b", status: "active" },
      ],
      highlightPath: ["comp-a", "sw-1", "r-2", "srv-b"],
    },
  },
  {
    id: "task-net-reach-02",
    title: "Segmented Branch Topology",
    family: "network-diagrams",
    questionType: "reachability",
    difficulty: "medium",
    seed: "ek-1042-b",
    verificationStatus: "fixture",
    question:
      "Can Computer A reach Server B given the two failed connections into Firewall F1?",
    referenceAnswer: "No",
    explanation:
      "Both connections from the left segment (Switch S1 and Switch S2) into Firewall F1 have failed. Computer A is isolated from Firewall F1, Switch S3, and Server B.",
    diagram: {
      width: 640,
      height: 360,
      nodes: [
        { id: "comp-a", label: "Computer A", role: "workstation", x: 85, y: 180 },
        { id: "sw-1", label: "Switch S1", role: "switch", x: 225, y: 100 },
        { id: "sw-2", label: "Switch S2", role: "switch", x: 225, y: 260 },
        { id: "fw-1", label: "Firewall F1", role: "firewall", x: 375, y: 180 },
        { id: "sw-3", label: "Switch S3", role: "switch", x: 505, y: 105 },
        { id: "srv-b", label: "Server B", role: "server", x: 545, y: 255 },
      ],
      edges: [
        { id: "e1", from: "comp-a", to: "sw-1", status: "active" },
        { id: "e2", from: "comp-a", to: "sw-2", status: "active" },
        { id: "e3", from: "sw-1", to: "sw-2", status: "active" },
        { id: "e4", from: "sw-1", to: "fw-1", status: "failed" },
        { id: "e5", from: "sw-2", to: "fw-1", status: "failed" },
        { id: "e6", from: "fw-1", to: "sw-3", status: "active" },
        { id: "e7", from: "sw-3", to: "srv-b", status: "active" },
      ],
      disconnectedNodeIds: ["fw-1", "sw-3", "srv-b"],
    },
  },
  {
    id: "task-net-failover-01",
    title: "Dual-Core Redundant Link Check",
    family: "network-diagrams",
    questionType: "failover-route",
    difficulty: "medium",
    seed: "ek-2089-a",
    verificationStatus: "fixture",
    question:
      "After the connection between Router R1 and Router R3 fails, is another route available from Computer A to Server B?",
    referenceAnswer: "Yes — route via Router R4",
    explanation:
      "Although the link R1–R3 is down, Computer A can still reach Server B through Computer A → Router R1 → Router R4 → Server B (or via Router R2 → Router R4 → Server B).",
    diagram: {
      width: 640,
      height: 360,
      nodes: [
        { id: "comp-a", label: "Computer A", role: "workstation", x: 85, y: 180 },
        { id: "r-1", label: "Router R1", role: "router", x: 225, y: 100 },
        { id: "r-2", label: "Router R2", role: "router", x: 225, y: 260 },
        { id: "r-3", label: "Router R3", role: "router", x: 405, y: 100 },
        { id: "r-4", label: "Router R4", role: "router", x: 405, y: 260 },
        { id: "srv-b", label: "Server B", role: "server", x: 550, y: 180 },
      ],
      edges: [
        { id: "e1", from: "comp-a", to: "r-1", status: "active" },
        { id: "e2", from: "comp-a", to: "r-2", status: "active" },
        { id: "e3", from: "r-1", to: "r-3", status: "failed" },
        { id: "e4", from: "r-1", to: "r-4", status: "active" },
        { id: "e5", from: "r-2", to: "r-4", status: "active" },
        { id: "e6", from: "r-3", to: "srv-b", status: "active" },
        { id: "e7", from: "r-4", to: "srv-b", status: "active" },
      ],
      highlightPath: ["comp-a", "r-1", "r-4", "srv-b"],
    },
  },
  {
    id: "task-net-cutedge-01",
    title: "Bridge Link Bottleneck",
    family: "network-diagrams",
    questionType: "disconnecting-link",
    difficulty: "hard",
    seed: "ek-2089-b",
    verificationStatus: "fixture",
    question: "Which single connection failure disconnects Server B from Computer A?",
    referenceAnswer: "Router R1 – Router R2",
    explanation:
      "The left cluster (Computer A, Switch S1, Switch S2, Router R1) and the right cluster (Router R2, Server B, Backup Node) are joined only by the single bridge between Router R1 and Router R2. Failing any other single link leaves an alternate path intact.",
    diagram: {
      width: 640,
      height: 360,
      nodes: [
        { id: "comp-a", label: "Computer A", role: "workstation", x: 80, y: 180 },
        { id: "sw-1", label: "Switch S1", role: "switch", x: 205, y: 100 },
        { id: "sw-2", label: "Switch S2", role: "switch", x: 205, y: 260 },
        { id: "r-1", label: "Router R1", role: "router", x: 325, y: 180 },
        { id: "r-2", label: "Router R2", role: "router", x: 445, y: 180 },
        { id: "srv-b", label: "Server B", role: "server", x: 560, y: 105 },
        { id: "srv-c", label: "Backup Node", role: "server", x: 560, y: 255 },
      ],
      edges: [
        { id: "e1", from: "comp-a", to: "sw-1", status: "active" },
        { id: "e2", from: "comp-a", to: "sw-2", status: "active" },
        { id: "e3", from: "sw-1", to: "r-1", status: "active" },
        { id: "e4", from: "sw-2", to: "r-1", status: "active" },
        { id: "e-bridge", from: "r-1", to: "r-2", status: "active" },
        { id: "e6", from: "r-2", to: "srv-b", status: "active" },
        { id: "e7", from: "r-2", to: "srv-c", status: "active" },
        { id: "e8", from: "srv-b", to: "srv-c", status: "active" },
      ],
      highlightEdgeId: "e-bridge",
      disconnectedNodeIds: ["r-2", "srv-b", "srv-c"],
    },
  },
  {
    id: "task-net-shortest-01",
    title: "Weighted Backbone Latency",
    family: "network-diagrams",
    questionType: "shortest-route",
    difficulty: "medium",
    seed: "ek-3310-a",
    verificationStatus: "fixture",
    question:
      "What is the shortest route by total latency (ms) from Computer A to Server B?",
    referenceAnswer:
      "Computer A → Router R2 → Router R4 → Router R3 → Server B (21 ms)",
    explanation:
      "Summing the edge latencies shows that the 4-hop path A → R2 (4 ms) → R4 (6 ms) → R3 (3 ms) → B (8 ms) totals 21 ms, beating the 3-hop alternatives A → R2 → R4 → B (24 ms) and A → R1 → R3 → B (30 ms).",
    diagram: {
      width: 640,
      height: 360,
      nodes: [
        { id: "comp-a", label: "Computer A", role: "workstation", x: 85, y: 180 },
        { id: "r-1", label: "Router R1", role: "router", x: 230, y: 95 },
        { id: "r-2", label: "Router R2", role: "router", x: 230, y: 265 },
        { id: "r-3", label: "Router R3", role: "router", x: 405, y: 95 },
        { id: "r-4", label: "Router R4", role: "router", x: 405, y: 265 },
        { id: "srv-b", label: "Server B", role: "server", x: 550, y: 180 },
      ],
      edges: [
        { id: "e1", from: "comp-a", to: "r-1", status: "active", label: "12 ms" },
        { id: "e2", from: "comp-a", to: "r-2", status: "active", label: "4 ms" },
        { id: "e3", from: "r-1", to: "r-3", status: "active", label: "10 ms" },
        { id: "e4", from: "r-2", to: "r-1", status: "active", label: "5 ms" },
        { id: "e5", from: "r-2", to: "r-4", status: "active", label: "6 ms" },
        { id: "e6", from: "r-3", to: "srv-b", status: "active", label: "8 ms" },
        { id: "e7", from: "r-4", to: "r-3", status: "active", label: "3 ms" },
        { id: "e8", from: "r-4", to: "srv-b", status: "active", label: "14 ms" },
      ],
      highlightPath: ["comp-a", "r-2", "r-4", "r-3", "srv-b"],
    },
  },
  {
    id: "task-net-shortest-02",
    title: "Minimal Hop Count Campus Path",
    family: "network-diagrams",
    questionType: "shortest-route",
    difficulty: "easy",
    seed: "ek-3310-b",
    verificationStatus: "fixture",
    question:
      "What is the shortest route by number of connections (hops) from Computer A to Server B?",
    referenceAnswer: "Computer A → Switch S1 → Server B (2 hops)",
    explanation:
      "Switch S1 has a direct active uplink to Server B, giving a 2-hop path (A → S1 → B). Routing through Router R1 or Router R2 requires 3 or 4 hops.",
    diagram: {
      width: 640,
      height: 360,
      nodes: [
        { id: "comp-a", label: "Computer A", role: "workstation", x: 85, y: 180 },
        { id: "sw-1", label: "Switch S1", role: "switch", x: 245, y: 105 },
        { id: "sw-2", label: "Switch S2", role: "switch", x: 245, y: 260 },
        { id: "r-1", label: "Router R1", role: "router", x: 410, y: 180 },
        { id: "r-2", label: "Router R2", role: "router", x: 410, y: 280 },
        { id: "srv-b", label: "Server B", role: "server", x: 550, y: 115 },
      ],
      edges: [
        { id: "e1", from: "comp-a", to: "sw-1", status: "active" },
        { id: "e2", from: "sw-1", to: "srv-b", status: "active" },
        { id: "e3", from: "sw-1", to: "r-1", status: "active" },
        { id: "e4", from: "comp-a", to: "sw-2", status: "active" },
        { id: "e5", from: "sw-2", to: "r-2", status: "active" },
        { id: "e6", from: "r-2", to: "r-1", status: "active" },
        { id: "e7", from: "r-1", to: "srv-b", status: "active" },
      ],
      highlightPath: ["comp-a", "sw-1", "srv-b"],
    },
  },
];

export const SAMPLE_EXPERIMENTS: ExperimentRecord[] = [
  {
    id: "exp-sample-reachability",
    name: "Campus Reachability Baseline",
    family: "network-diagrams",
    questionType: "reachability",
    difficulty: "easy",
    taskCount: 2,
    seed: "ek-1042",
    origin: "sample",
    verificationStatus: "fixture",
    evaluationStatus: "not-evaluated",
    createdAt: "2026-11-28T10:00:00Z",
    taskIds: ["task-net-reach-01", "task-net-reach-02"],
    notes:
      "Demonstrates connected and partitioned topologies using static interface fixtures.",
  },
  {
    id: "exp-sample-failover",
    name: "Single-Link Failure Resilience",
    family: "network-diagrams",
    questionType: "failover-route",
    difficulty: "hard",
    taskCount: 2,
    seed: "ek-2089",
    origin: "sample",
    verificationStatus: "fixture",
    evaluationStatus: "not-evaluated",
    createdAt: "2026-11-28T11:15:00Z",
    taskIds: ["task-net-failover-01", "task-net-cutedge-01"],
    notes:
      "Pairs a redundant failover topology with a single-bridge bottleneck fixture.",
  },
  {
    id: "exp-sample-shortest",
    name: "Weighted vs Hop-Count Routing",
    family: "network-diagrams",
    questionType: "shortest-route",
    difficulty: "medium",
    taskCount: 2,
    seed: "ek-3310",
    origin: "sample",
    verificationStatus: "fixture",
    evaluationStatus: "not-evaluated",
    createdAt: "2026-11-28T12:30:00Z",
    taskIds: ["task-net-shortest-01", "task-net-shortest-02"],
    notes:
      "Tests whether a vision model reads numeric link weights instead of assuming fewest hops.",
  },
];

export function selectFixtureTaskIds(
  questionType: QuestionType,
  difficulty: DifficultyLevel,
): string[] {
  const exactMatches = SAMPLE_TASKS.filter(
    (task) => task.questionType === questionType && task.difficulty === difficulty,
  );
  if (exactMatches.length > 0) {
    return exactMatches.map((task) => task.id);
  }

  const typeMatches = SAMPLE_TASKS.filter(
    (task) => task.questionType === questionType,
  );
  if (typeMatches.length > 0) {
    return typeMatches.map((task) => task.id);
  }

  return [SAMPLE_TASKS[0].id];
}

export function getTaskById(taskId: string): VisualTask | undefined {
  return SAMPLE_TASKS.find((task) => task.id === taskId);
}
