import { ExperimentRecord, VisualTask } from "@/types/ekayantra";

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { cache: "no-store", ...options });
  } catch {
    throw new Error("Cannot reach the backend. Check that FastAPI is running and retry.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    throw new Error(typeof detail === "string" ? detail : Array.isArray(detail)
      ? detail.map((item: { loc: (string | number)[]; msg: string }) => {
          const field = item.loc.slice(1).join(".");
          return field ? `${field}: ${item.msg}` : item.msg;
        }).join("; ")
      : `Backend request failed (${response.status}). Check that FastAPI is running at the configured backend URL, then retry.`);
  }
  return response.json();
}

export type ExperimentDetail = { experiment: ExperimentRecord; tasks: VisualTask[] };
