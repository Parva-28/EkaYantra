import React from "react";

type StatusTone = "neutral" | "info" | "planned" | "warning";

interface StatusBadgeProps {
  label: string;
  tone?: StatusTone;
}

const TONE_CLASSES: Record<StatusTone, string> = {
  neutral: "border-[#E4E1DB] bg-[#F7F5F0] text-[#4A525C]",
  info: "border-[#C7DBEE] bg-[#E8F1FA] text-[#2A537A]",
  planned: "border-[#E4E1DB] bg-[#F4F2EC] text-[#666E78]",
  warning: "border-[#E6CEBF] bg-[#FAF1EB] text-[#854626]",
};

export function StatusBadge({ label, tone = "neutral" }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-medium border whitespace-nowrap ${TONE_CLASSES[tone]}`}
    >
      {label}
    </span>
  );
}
