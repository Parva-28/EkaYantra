import { SAMPLE_EXPERIMENTS, SAMPLE_TASKS } from "@/data/fixtures";
import {
  DifficultyLevel,
  ExperimentRecord,
  ImageFamilyId,
  QuestionType,
} from "@/types/ekayantra";

const STORAGE_KEY = "ekayantra.experiments.v1";
const STORAGE_CHANGE_EVENT = "ekayantra-experiments-changed";

const VALID_FAMILIES: ImageFamilyId[] = [
  "network-diagrams",
  "financial-charts",
  "object-scenes",
  "bar-pie-charts",
  "table-grids",
  "flowcharts",
  "earthquakes",
  "lab-reports",
  "ecg-strips",
  "chest-phantoms",
  "cold-chain",
  "air-stations",
  "flood-maps",
  "water-reports",
  "inspection",
  "electricity",
  "solar-thermal",
  "access-plans",
  "river-gauges",
  "house-blueprints",
  "vehicle-blueprints",
  "circuit-schematics",
  "cad-drawings",
  "inventory-reports",
  "geometry-grids",
];
const VALID_QUESTION_TYPES: QuestionType[] = [
  "reachability",
  "failover-route",
  "disconnecting-link",
  "shortest-route",
  "minimum-cut",
  "trend",
  "threshold",
  "comparison",
  "candlestick",
  "counting",
  "occlusion",
  "relative-position",
  "bar-comparison",
  "bar-difference",
  "pie-share",
  "cell-lookup",
  "row-aggregate",
  "schedule-free",
  "decision-trace",
  "branch-count",
  "grid-path",
  "quake-window",
  "lab-range",
  "ecg-count",
  "phantom-region",
  "cold-duration",
  "air-highest",
  "flood-road",
  "water-limit",
  "missing-part",
  "first-overload",
  "hottest-panel",
  "access-route",
  "water-threshold",
  "plan-width",
  "vehicle-wheelbase",
  "circuit-trace",
  "cad-hole",
  "inventory-shortage",
  "grid-area",
  "grid-symmetry",
  "described-scene",
];
const VALID_DIFFICULTIES: DifficultyLevel[] = ["easy", "medium", "hard"];
const VALID_TASK_IDS = new Set(SAMPLE_TASKS.map((task) => task.id));

export interface LoadedExperimentsResult {
  experiments: ExperimentRecord[];
  storageWarning: string | null;
}

const SERVER_SNAPSHOT: LoadedExperimentsResult = {
  experiments: SAMPLE_EXPERIMENTS,
  storageWarning: null,
};

let cachedRawValue: string | null | undefined = undefined;
let cachedSnapshot: LoadedExperimentsResult = SERVER_SNAPSHOT;

function isValidExperimentRecord(value: unknown): value is ExperimentRecord {
  if (!value || typeof value !== "object") {
    return false;
  }

  const candidate = value as Partial<ExperimentRecord>;
  return (
    typeof candidate.id === "string" &&
    candidate.id.trim().length > 0 &&
    typeof candidate.name === "string" &&
    candidate.name.trim().length > 0 &&
    typeof candidate.family === "string" &&
    VALID_FAMILIES.includes(candidate.family as ImageFamilyId) &&
    typeof candidate.questionType === "string" &&
    VALID_QUESTION_TYPES.includes(candidate.questionType as QuestionType) &&
    typeof candidate.difficulty === "string" &&
    VALID_DIFFICULTIES.includes(candidate.difficulty as DifficultyLevel) &&
    typeof candidate.taskCount === "number" &&
    Number.isFinite(candidate.taskCount) &&
    candidate.taskCount >= 1 &&
    typeof candidate.seed === "string" &&
    candidate.seed.trim().length > 0 &&
    Array.isArray(candidate.taskIds)
  );
}

function sanitizeExperiment(record: ExperimentRecord): ExperimentRecord {
  const safeTaskIds = record.taskIds.filter((id) => VALID_TASK_IDS.has(id));
  return {
    ...record,
    origin: "local-preview",
    verificationStatus: "fixture",
    evaluationStatus: "not-evaluated",
    createdAt:
      typeof record.createdAt === "string" && record.createdAt.length > 0
        ? record.createdAt
        : new Date().toISOString(),
    taskIds: safeTaskIds.length > 0 ? safeTaskIds : [SAMPLE_TASKS[0].id],
  };
}

function notifyStorageChanged(): void {
  cachedRawValue = undefined;
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(STORAGE_CHANGE_EVENT));
  }
}

export function subscribeToExperiments(onStoreChange: () => void): () => void {
  if (typeof window === "undefined") {
    return () => {};
  }

  const handleChange = () => {
    cachedRawValue = undefined;
    onStoreChange();
  };

  window.addEventListener("storage", handleChange);
  window.addEventListener(STORAGE_CHANGE_EVENT, handleChange);
  return () => {
    window.removeEventListener("storage", handleChange);
    window.removeEventListener(STORAGE_CHANGE_EVENT, handleChange);
  };
}

export function getServerExperimentsSnapshot(): LoadedExperimentsResult {
  return SERVER_SNAPSHOT;
}

/**
 * Reads user-created experiment previews from localStorage and merges them
 * ahead of built-in sample experiments. Cached by raw string for useSyncExternalStore.
 */
export function loadSavedExperiments(): LoadedExperimentsResult {
  if (typeof window === "undefined") {
    return SERVER_SNAPSHOT;
  }

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw === cachedRawValue) {
      return cachedSnapshot;
    }

    cachedRawValue = raw;

    if (!raw) {
      cachedSnapshot = SERVER_SNAPSHOT;
      return cachedSnapshot;
    }

    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      cachedSnapshot = {
        experiments: SAMPLE_EXPERIMENTS,
        storageWarning:
          "Saved local experiment data had an unexpected format and was ignored. Sample experiments remain available.",
      };
      return cachedSnapshot;
    }

    const validSaved = parsed
      .filter(isValidExperimentRecord)
      .map(sanitizeExperiment);

    const droppedCount = parsed.length - validSaved.length;
    const storageWarning =
      droppedCount > 0
        ? `Ignored ${droppedCount} invalid saved record(s) from browser storage.`
        : null;

    cachedSnapshot = {
      experiments: [...validSaved, ...SAMPLE_EXPERIMENTS],
      storageWarning,
    };
    return cachedSnapshot;
  } catch {
    cachedSnapshot = {
      experiments: SAMPLE_EXPERIMENTS,
      storageWarning:
        "Could not parse saved experiments in browser storage. Showing built-in sample experiments instead.",
    };
    return cachedSnapshot;
  }
}

export function saveLocalExperiment(
  experiment: ExperimentRecord,
): { saved: boolean; error: string | null } {
  if (typeof window === "undefined") {
    return { saved: false, error: "Browser storage is unavailable." };
  }

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    let existing: ExperimentRecord[] = [];
    if (raw) {
      const parsed: unknown = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        existing = parsed.filter(isValidExperimentRecord).map(sanitizeExperiment);
      }
    }

    const next = [sanitizeExperiment(experiment), ...existing];
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    notifyStorageChanged();
    return { saved: true, error: null };
  } catch {
    return {
      saved: false,
      error: "Unable to save this preview in localStorage.",
    };
  }
}

export function deleteLocalExperiment(id: string): void {
  if (typeof window === "undefined") {
    return;
  }

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return;
    }

    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) {
      return;
    }

    const next = parsed
      .filter(isValidExperimentRecord)
      .filter((exp) => exp.id !== id);
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    notifyStorageChanged();
  } catch {
    // Ignore malformed storage on delete
  }
}

export function clearCorruptOrSavedExperiments(): void {
  if (typeof window === "undefined") {
    return;
  }

  try {
    window.localStorage.removeItem(STORAGE_KEY);
    notifyStorageChanged();
  } catch {
    // Ignore storage access errors
  }
}
