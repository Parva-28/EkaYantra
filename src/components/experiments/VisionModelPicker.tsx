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
  // A hosted copy has no local server, so the local models are listed for information and cannot be picked.
  const elsewhere: string[] = localModels.length === 0 ? [...LAPTOP_MODELS] : [];
  const models = [...options.models, ...offlineModels, ...(setupModel ? [setupModel] : []), ...elsewhere];

  return (
    <fieldset className="vision-picker space-y-2" disabled={disabled}>
      <legend className="text-sm font-semibold">Vision model</legend>
      <div className="vision-picker-grid">
        {models.map(model => {
          const nvidia = model === options.nvidiaModel;
          const local = localModels.includes(model) || elsewhere.includes(model);
          const provider = nvidia ? "NVIDIA Build" : elsewhere.includes(model) ? "Runs offline on a local computer · results saved"
            : local ? "On this computer" : options.provider;
          const badge = nvidia ? "NV" : local ? "PC" : provider === "OpenRouter" ? "OR" : provider.slice(0, 2).toUpperCase();
          const offline = offlineModels.includes(model);
          const unavailable = model === setupModel || offline || elsewhere.includes(model);

          return (
            <label className="vision-option" key={model} data-provider={nvidia ? "nvidia" : local ? "local" : "router"}>
              <input className="sr-only" type="radio" name={group} value={model}
                checked={selected === model} disabled={unavailable} onChange={() => onSelect(model)} />
              <span className="vision-provider-badge" aria-hidden="true">{badge}</span>
              <span className="vision-option-copy">
                <strong>{modelLabel(model)}</strong>
                <small>{provider}{offline ? " · Server offline" : model === setupModel ? " · Setup required" : ""}</small>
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
      {elsewhere.length > 0 && <p className="text-xs text-muted">
        EkaYantra also evaluates models fully offline with llama.cpp. This web demo runs on a small free server,
        so try the API models here and see the local models’ replies and scores in{" "}
        <Link className="analytics-link" href="/method">Method</Link>.
      </p>}
    </fieldset>
  );
}
