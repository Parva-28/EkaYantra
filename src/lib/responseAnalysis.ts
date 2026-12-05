import type { EvaluationResult, VisualTask } from "@/types/ekayantra";

export function responseAnalysis(task: VisualTask, result?: EvaluationResult) {
  if (!result) return {reason:"This task has no saved model response."};
  if (result.status==="error") return {reason:result.error || "The provider request failed before a graded answer was received."};
  if (result.status==="unscorable") return {reason:"The reply could not be read as an answer in the required format.",observation:task.explanation};
  const answer=result.expectedAnswer ?? task.referenceAnswer;
  const reason=result.status==="correct"
    ? `The model answered “${result.prediction}”, which matches the verified answer “${answer}”.`
    : `The model answered “${result.prediction}”. The verified answer is “${answer}”. ${task.explanation}`;
  if (result.status==="correct") return {reason,observation:task.explanation};
  const diagram=task.diagram as Record<string,unknown>;
  let observation=task.explanation;
  let possible: string | undefined;
  if (Array.isArray(diagram.values) && ["air-highest","water-limit","hottest-panel"].includes(task.questionType)) {
    observation=`The displayed readings are ${diagram.values.map((value,i)=>`${"ABC"[i]} = ${value}`).join(", ")}. ${task.explanation}`;
    const predicted=result.prediction?.trim().toUpperCase();
    if (predicted && /^[ABC]$/.test(predicted)) {
      possible=task.questionType==="hottest-panel"
        ? `Selecting panel ${predicted} is consistent with confusing a panel label or judging its colour without comparing the printed peak temperatures.`
        : task.questionType==="air-highest"
        ? `Selecting station ${predicted} is consistent with confusing a station label or comparing map position instead of its displayed reading and category.`
        : `Selecting sample ${predicted} is consistent with misreading the row or comparing its number with the wrong limit.`;
    }
  } else if (task.questionType==="lab-range") {
    observation=`The report shows potassium ${diagram.result} mmol/L and an inclusive interval of ${diagram.low}–${diagram.high} mmol/L. ${task.explanation}`;
    possible="The model may have misread the result or applied the interval boundaries incorrectly. Values equal to either boundary are within the printed interval.";
  } else if (task.questionType==="flood-road") {
    possible=`The answer is consistent with confusing the road labels or overlooking where road ${answer} enters the blue flood area. The proof identifies the road that intersects that area.`;
  } else if (task.questionType==="quake-window") {
    possible="The model may have compared the duration of motion instead of the largest absolute peak, or assigned the peak to the wrong time window.";
  } else if (task.questionType==="ecg-count") {
    possible="The model may have counted peaks outside the marked interval or mistaken smaller waveform deflections for R peaks. The proof marks the peaks included in the count.";
  } else if (task.questionType==="phantom-region") {
    possible="The model may have confused the image-region labels or overlooked the inserted bright marker. The proof outlines the marker's position.";
  } else if (result.matchedMisconceptions?.length) {
    possible=result.matchedMisconceptions.join(". ");
  }
  return {reason, observation, possible};
}
