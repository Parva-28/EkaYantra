import { ImageViewer } from "@/components/ui/ImageViewer";
import { NetworkDiagram } from "@/components/diagram/NetworkDiagram";
import { NetworkDiagramSpec, VisualTask } from "@/types/ekayantra";

function isNetworkDiagramSpec(
  diagram: VisualTask["diagram"],
): diagram is NetworkDiagramSpec {
  return Boolean(
    diagram &&
      typeof diagram === "object" &&
      "nodes" in diagram &&
      Array.isArray((diagram as NetworkDiagramSpec).nodes) &&
      "edges" in diagram &&
      Array.isArray((diagram as NetworkDiagramSpec).edges),
  );
}

export function TaskImage({
  task,
  explanation = false,
}: {
  task: VisualTask;
  explanation?: boolean;
}) {
  const isScene = task.questionType === "described-scene";
  if (!task.questionImage) {
    if (!isNetworkDiagramSpec(task.diagram)) {
      return null;
    }
    return (
      <NetworkDiagram
        diagram={task.diagram}
        title={task.title}
        showReferenceHighlights={explanation}
      />
    );
  }

  if (explanation && !isScene && !task.explanationImage) {
    return null;
  }

  return (
    <figure className="space-y-2">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        key={task.id + (explanation ? "-proof" : "-clean")}
        src={explanation ? task.explanationImage || task.questionImage : task.questionImage}
        alt={
          explanation
            ? "Answer explanation with proof overlay"
            : isScene ? "Generated scene" : `Clean question PNG for ${task.title}`
        }
        className="w-full rounded-lg border border-[#E4E1DB] bg-white"
      />
      <figcaption className="text-xs text-[#5A626C] flex flex-wrap items-center gap-x-2 gap-y-1">
        <span>
          {explanation
            ? isScene && !task.annotation ? "Saved scene image" : "Explanation image · reviewer proof."
            : isScene ? (task.source === "User-uploaded image" ? "Uploaded image" : "Scene image") : "Clean question PNG · model input."}
        </span>
        <ImageViewer src={(explanation ? task.explanationImage || task.questionImage : task.questionImage)!} label={(explanation ? "Verification proof" : "Clean input") + " · " + task.title}/>
      </figcaption>
    </figure>
  );
}

export function VerificationEvidence({ task }: { task: VisualTask }) {
  if (!task.answerVerification) return null;
  return <p className="text-xs text-[#4A525C]">
    {task.answerVerification.agreed
      ? "Reference answer independently checked."
      : "Reference answer needs review."}
  </p>;
}
