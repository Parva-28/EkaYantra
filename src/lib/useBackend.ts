"use client";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/backend";

export function useBackend<T>(path: string | null) {
  const [result, setResult] = useState<{ path: string; data?: T; error?: string } | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!path) return;
    let cancelled = false;
    api<T>(path).then(data => {
      if (!cancelled) setResult({ path, data });
    }).catch(error => {
      if (!cancelled) setResult({ path, error: error.message });
    });
    return () => { cancelled = true; };
  }, [path, attempt]);
  const current = result?.path === path ? result : null;
  const refresh = useCallback(() => setAttempt(value => value + 1), []);
  return { data: current?.data, error: current?.error, loading: Boolean(path && !current), refresh, retry: () => { setResult(null); refresh(); } };
}
