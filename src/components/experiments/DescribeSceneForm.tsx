"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useId, useRef, useState, useSyncExternalStore, useTransition } from "react";
import { api } from "@/lib/backend";
import { useBackend } from "@/lib/useBackend";
import { ExperimentRecord } from "@/types/ekayantra";

const subscribe = () => () => {};

export function DescribeSceneForm({ initialPrompt = "" }: { initialPrompt?: string }) {
  const router = useRouter();
  const fieldId = useId();
  const hydrated = useSyncExternalStore(subscribe, () => true, () => false);
  const providers = useBackend<{ provider: string; status: string }[]>("/models");
  const needsKey = providers.data?.some((p) => p.provider === "Cloudflare" && p.status === "Missing configuration") ?? false;
  const [prompt, setPrompt] = useState(initialPrompt);
  const [generating, setGenerating] = useState(false);
  const [navigating, startTransition] = useTransition();
  const busy = generating || navigating;
  const [error, setError] = useState("");
  const inFlight = useRef(false);
  const submission = useRef<{ prompt: string; key: string } | null>(null);

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current || navigating) return;
    const text = prompt.trim();
    if (!text || Array.from(text).length > 2048) {
      document.getElementById(fieldId)?.focus();
      setError("Enter a description between 1 and 2,048 characters.");
      return;
    }
    inFlight.current = true;
    setGenerating(true);
    setError("");
    try {
      if (submission.current?.prompt !== text) {
        const key = Array.from(crypto.getRandomValues(new Uint32Array(4)),
          (value) => value.toString(16).padStart(8, "0"),
        ).join("");
        submission.current = { prompt: text, key };
      }
      const experiment = await api<ExperimentRecord>("/scenes/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": submission.current.key },
        body: JSON.stringify({ prompt: text }),
      });
      submission.current = null;
      startTransition(() => router.push(`/experiments/${experiment.id}`));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not generate the scene.");
    } finally {
      setGenerating(false);
      inFlight.current = false;
    }
  }

  return (
    <form onSubmit={generate} aria-busy={busy} className="space-y-4 rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-5">
      <div className="space-y-1.5">
        <label htmlFor={fieldId} className="block text-sm font-medium text-[#252A30]">Scene description</label>
        <textarea
          id={fieldId}
          name="scene-description"
          value={prompt}
          onChange={(event) => setPrompt(event.target.value)}
          disabled={!hydrated || busy}
          aria-describedby={`${fieldId}-help`}
          placeholder="A boy fishing beside a river with his dog at sunset"
          rows={4}
          className="w-full rounded-md border border-[#D9D5CD] bg-white px-3 py-2 text-sm"
        />
        <p id={`${fieldId}-help`} className="text-xs text-[#5A626C]">
          Cloudflare FLUX generates one image from your description. You’ll review it before evaluation.
        </p>
      </div>
      {needsKey && <p role="status" className="text-sm">Generating a new scene needs your own Cloudflare Workers AI key. The programmatic image families need no key. <Link className="underline" href="/models">Connect Cloudflare (optional)</Link></p>}
      {busy && <p role="status" className="text-sm text-[#2A537A]">Generating your scene…</p>}
      {error && <p role="alert" className="rounded-md border border-[#E9C8BE] bg-[#FDF1ED] px-4 py-3 text-sm text-[#9E3B2B]">{error}</p>}
      <button type="submit" disabled={!hydrated || busy || needsKey}
        className="rounded-md bg-[#4779A8] px-4 py-2 text-sm font-medium text-white disabled:opacity-60">
        {busy ? "Generating…" : "Generate scene"}
      </button>
    </form>
  );
}

export function DescribeSceneView() {
  return (
    <div className="max-w-2xl space-y-5">
      <div className="space-y-2">
        <Link href="/experiments/new" className="text-xs text-[#4779A8] underline">Create experiment</Link>
        <h1 className="text-2xl font-semibold text-[#252A30]">Describe a scene</h1>
      </div>
      <DescribeSceneForm />
    </div>
  );
}

