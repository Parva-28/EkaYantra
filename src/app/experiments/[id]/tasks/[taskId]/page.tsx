import { Suspense } from "react";
import { TaskEvidence } from "@/components/experiments/TaskEvidence";

export default function Page() {
  return <Suspense fallback={<p>Loading task evidence…</p>}><TaskEvidence /></Suspense>;
}
