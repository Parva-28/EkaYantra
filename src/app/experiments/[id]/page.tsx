import { Suspense } from "react";
import { ExperimentDetailView } from "@/components/experiments/ExperimentDetailView";

export default function ExperimentDetailPage() {
  return (
    <Suspense
      fallback={
        <div className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-8 text-sm text-[#5A626C]">
          Loading experiment configuration...
        </div>
      }
    >
      <ExperimentDetailView />
    </Suspense>
  );
}
