const modelNames: Record<string, string> = {
  "Qwen3VL-2B-Instruct-Q4_K_M": "Qwen3-VL 2B Instruct",
  "SmolVLM-500M-Instruct-Q8_0": "SmolVLM 500M Instruct",
  "nemotron-3.5-super-vl": "Nemotron 3.5 Super VL",
  "nemotron-3.5-super-vl-120b-a12b": "Nemotron 3.5 Super VL 120B",
  "nemotron-3-nano-omni-30b-a3b-reasoning": "Nemotron 3 Nano Omni 30B",
  "qwen3.8-27b": "Qwen 3.8 27B",
  "gpt-4o-mini": "GPT-4o mini",
  "gemini-2.5-flash-lite": "Gemini 2.5 Flash-Lite",
  "mistral-large-4-1t-a52b": "Mistral Large 4",
  "flux-1-schnell": "FLUX.1 schnell",
};

/** Small vision models that ran offline on the developer's laptop through llama.cpp; a hosted copy cannot reach them. */
export const LAPTOP_MODELS = ["local/SmolVLM-500M-Instruct-Q8_0", "local/Qwen3VL-2B-Instruct-Q4_K_M"] as const;

export function modelLabel(modelId: string): string {
  const name = (modelId.split("/").at(-1) || modelId).replace(/:free$/, "");
  const label = modelNames[name] ?? name;
  return modelId.startsWith("mock/") ? `Mock · ${label}` : label;
}

export function savedRunLabel(modelId: string, runNumber: number): string {
  return `${modelLabel(modelId)} · Run ${runNumber}`;
}
