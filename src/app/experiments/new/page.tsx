import { Suspense } from "react";
import { CreateExperimentForm } from "@/components/experiments/CreateExperimentForm";

export default function NewExperimentPage() {
  return (
    <Suspense
      fallback={
        <div className="rounded-lg border border-[#E4E1DB] bg-[#FFFEFB] p-8 text-sm text-[#5A626C]">
          Loading experiment builder...
        </div>
      }
    >
      <CreateExperimentForm />
    </Suspense>
  );
}
