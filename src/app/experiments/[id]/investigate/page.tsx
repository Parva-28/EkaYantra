import {Suspense} from "react";
import {Investigations} from "@/components/experiments/Investigations";
export default function Page(){return <Suspense fallback={<p>Loading investigation?</p>}><Investigations/></Suspense>;}