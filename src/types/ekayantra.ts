export type ImageFamilyId =
  | "network-diagrams"
  | "financial-charts"
  | "object-scenes"
  | "bar-pie-charts"
  | "table-grids"
  | "flowcharts"
  | "earthquakes"
  | "lab-reports"
  | "ecg-strips"
  | "chest-phantoms"
  | "cold-chain"
  | "air-stations"
  | "flood-maps"
  | "water-reports"
  | "inspection"
  | "electricity"
  | "solar-thermal"
  | "access-plans"
  | "river-gauges"
  | "house-blueprints"
  | "vehicle-blueprints"
  | "circuit-schematics"
  | "cad-drawings"
  | "inventory-reports"
  | "geometry-grids";

export type QuestionType =
  | "reachability"
  | "failover-route"
  | "disconnecting-link"
  | "shortest-route"
  | "minimum-cut"
  | "highest-sales"
  | "lowest-sales"
  | "largest-increase"
  | "trend"
  | "threshold"
  | "comparison"
  | "candlestick"
  | "counting"
  | "occlusion"
  | "relative-position"
  | "described-scene"
  | "bar-comparison"
  | "bar-difference"
  | "pie-share"
  | "cell-lookup"
  | "row-aggregate"
  | "schedule-free"
  | "decision-trace"
  | "branch-count"
  | "grid-path"
  | "quake-window"
  | "lab-range"
  | "ecg-count"
  | "phantom-region"
  | "cold-duration"
  | "air-highest"
  | "flood-road"
  | "water-limit"
  | "missing-part"
  | "first-overload"
  | "hottest-panel"
  | "access-route"
  | "water-threshold"
  | "plan-width"
  | "vehicle-wheelbase"
  | "circuit-trace"
  | "cad-hole"
  | "inventory-shortage"
  | "grid-area"
  | "grid-symmetry";

export type DifficultyLevel = "easy" | "medium" | "hard";

/**
 * Distinguishes built-in UI fixtures from tasks verified by independent
 * backend checkers, human-reviewed scenes, or unverified uploads.
 */
export type VerificationStatus =
  | "fixture"
  | "verified"
  | "unverified"
  | "needs-review"
  | "human-verified";

export type EvaluationStatus = "not-evaluated" | "queued" | "evaluated";

export type EvaluationOptions = { hostedDemo?: boolean; localModel?: string; localModels?: string[]; nvidiaModel?: string; provider: string; models: string[] };
export type EvaluationResultStatus =
  | "correct"
  | "incorrect"
  | "unscorable"
  | "error";

export type ComparisonVariant = "original" | "rearranged" | "link-failure" | "essential-failure" | "backup-failure";

export interface ComparisonTask {
  setIndex: number;
  setSeed?: string;
  variant: ComparisonVariant;
  changedLinkId?: string;
  failureType?: "critical" | "backup";
}

/** A set's two failed-link diagrams scored together: passed only when both answers are correct. */
export interface FailurePair { eligible: number; scored: number; passed: number; singleCorrect: number }

export interface EvaluationMetrics {
  accuracy: {
    eligible: number;
    graded: number;
    correct: number;
    incorrect: number;
    unscorable: number;
    failed: number;
    missing: number;
    reportedCost: number | null;
    costReportedFor: number;
  };
  failedLinks?: Record<"all" | "essential" | "backup", { correct: number; graded: number; attempted: number; eligible: number }>;
  failurePair?: FailurePair;
  pairs: Record<
    "layout" | "criticalFailure" | "backupRoute",
    { eligible: number; scored: number; passed: number }
  >;
}

export interface EvaluationResult {
  expectedAnswer?: string;
  imageSha256?: string;
  providerModel?: string;
  question?: string;
  taskId: string;
  status: EvaluationResultStatus;
  prediction?: string;
  rawResponse?: string;
  finishReason?: string;
  parsedAnswer?: string | null;
  error?: string;
  latencyMs: number;
  matchedMisconceptions?: string[];
  usage?: { total_tokens?: number; cost?: number };
  modelInputPrompt?: string;
}

export interface EvaluationRun {
  stopReason?: string;
  requestSettings?: { maxOutputTokens?: number; reasoningEffort?: "none"; stopOnEmptyLimit?: boolean; responseInstruction?: string; temperature?: number; imageDetail?: string; freeOnly?: boolean } | null;
  id: string;
  provider?: string;
  metrics?: EvaluationMetrics;
  model: string;
  status:
    | "queued"
    | "running"
    | "completed"
    | "partial"
    | "failed"
    | "interrupted";
  createdAt: string;
  taskCount: number;
  summary: Record<EvaluationResultStatus, number>;
  results: EvaluationResult[];
}

export type ExperimentOrigin = "sample" | "local-preview" | "generated";

export type NetworkNodeRole =
  | "workstation"
  | "router"
  | "switch"
  | "firewall"
  | "server";

export interface NetworkNode {
  id: string;
  label: string;
  role: NetworkNodeRole;
  x: number;
  y: number;
}

export interface NetworkEdge {
  id: string;
  from: string;
  to: string;
  status: "active" | "failed";
  label?: string;
}

export interface NetworkDiagramSpec {
  width: number;
  height: number;
  nodes: NetworkNode[];
  edges: NetworkEdge[];
  highlightPath?: string[];
  highlightEdgeId?: string;
  disconnectedNodeIds?: string[];
}

export interface AnswerVerificationEvidence {
  agreed: boolean;
  primaryLabel?: string;
  primaryAnswer?: string;
  independentLabel?: string;
  independentAnswer?: string;
  specSha256?: string;
  graphSha256: string;
  checkerVersion?: string;
  networkx?: { reachable?: boolean; path?: string[] };
  bfs?: { reachable?: boolean; visited?: string[] };
}

export type SceneOval = {left:number; top:number; right:number; bottom:number};

export interface VisualTask {
  provider?: string;
  annotation?: SceneOval;
  subject?: string;
  source?: string;
  imageSha256?: string;
  comparison?: ComparisonTask;
  experimentId?: string;
  assumptions?: string;
  questionImage?: string;
  explanationImage?: string;
  modelInputImage?: string;
  generatorVersion?: string;
  answerVerification?: AnswerVerificationEvidence;
  layoutValidation?: { passed: boolean; constraints: string[]; errors: string[] };
  misconceptionAnswers?: { label: string; answer: string }[];
  reviewedAt?: string;
  id: string;
  title: string;
  family: ImageFamilyId;
  questionType: QuestionType;
  difficulty: DifficultyLevel;
  seed: string;
  verificationStatus: VerificationStatus;
  question: string;
  referenceAnswer: string;
  explanation: string;
  diagram: NetworkDiagramSpec | Record<string, unknown>;
}

export interface ExperimentRecord {
  mode?: "uploaded-images" | "network-comparison" | "controlled-network-benchmark" | "described-scene" | "monthly-sales";
  inputFingerprint?: string;
  comparisonSetCount?: number;
  scenePrompt?: string;
  reviewedAt?: string;
  generatorVersion?: string;
  requestedTaskCount?: number;
  id: string;
  name: string;
  family: ImageFamilyId;
  questionType: QuestionType;
  difficulty: DifficultyLevel;
  taskCount: number;
  seed: string;
  origin: ExperimentOrigin;
  verificationStatus: VerificationStatus;
  evaluationStatus: EvaluationStatus;
  createdAt: string;
  taskIds: string[];
  notes?: string;
}

export interface ImageFamilyOption {
  id: ImageFamilyId;
  label: string;
  description: string;
  available: boolean;
  statusLabel: string;
  modelSummary: string;
}

export interface UploadedTaskDraft {
  fileName: string;
  previewUrl: string;
  question: string;
  verificationStatus: "unverified";
}

