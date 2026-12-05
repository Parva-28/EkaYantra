import { Suspense } from "react";
import { TaskReview } from "@/components/experiments/TaskReview";
export default function Page(){return <Suspense fallback={<p>Loading saved review?</p>}><TaskReview /></Suspense>;}