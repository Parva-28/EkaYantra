import { useId } from "react";
import Link from "next/link";
import { LAPTOP_MODELS, modelLabel } from "@/lib/modelLabels";
import type { EvaluationOptions } from "@/types/ekayantra";

export function VisionModelPicker({ options, selected, disabled, onSelect }: {
  options: EvaluationOptions;
  selected?: string;
  disabled: boolean;
  onSelect: (model: string) => void;
}) {
  const group = useId();
  const setupModel = options.nvidiaModel && !options.models.includes(options.nvidiaModel) ? options.nvidiaModel : undefined;
  const localModels = options.localModels ?? (options.localModel ? [options.localModel] : []);
  const offlineModels = localModels.filter(model => !options.models.includes(model));
  const models = [...options.models, ...offlineModels, ...(setupModel ? [setupModel] : [])];

  return (
    <fieldset className="vision-picker space-y-2" disabled={disabled}>
      <legend className="text-sm font-semibold">Vision model</legend>
      <div className="vision-picker-grid">
        {models.map(model => {
          const nvidia = model === options.nvidiaModel;
          const local = localModels.includes(model);
          const provider = nvidia ? "NVIDIA Build" : local ? "On this computer" : options.provider;
          const badge = nvidia ? "NV" : local ? "PC" : provider === "OpenRouter" ? "OR" : provider.slice(0, 2).toUpperCase();
          const offline = offlineModels.includes(model);
          const unavailable = model === setupModel || offline;

          return (
            <label className="vision-option" key={model} data-provider={nvidia ? "nvidia" : local ? "local" : "router"}>
              <input className="sr-only" type="radio" name={group} value={model}
                checked={selected === model} disabled={unavailable} onChange={() => onSelect(model)} />
              <span className="vision-provider-badge" aria-hidden="true">{badge}</span>
              <span className="vision-option-copy">
                <strong>{modelLabel(model)}</strong>
                <small>{provider}{offline ? " · Server offline" : unavailable ? " · Setup required" : ""}</small>
              </span>
              <span className="vision-option-indicator" aria-hidden="true" />
            </label>
          );
        })}
      </div>
      {setupModel && <p className="text-xs text-muted">
        <Link className="analytics-link" href="/models">Set up NVIDIA Build</Link> to enable Mistral Large 4.
      </p>}
      {offlineModels.length > 0 && <p className="text-xs text-muted">
        Start the offline model’s local server, then refresh this page.
      </p>}
      {localModels.length === 0 && <p className="text-xs text-muted">
        The models above run through APIs, so you can try them here.{" "}
        {LAPTOP_MODELS.map(modelLabel).join(" and ")} ran offline on the developer’s laptop with llama.cpp,
        so this hosted demo cannot reach them. Their saved replies and scores are in{" "}
        <Link className="analytics-link" href="/method">Method</Link>.
      </p>}
    </fieldset>
  );
}
