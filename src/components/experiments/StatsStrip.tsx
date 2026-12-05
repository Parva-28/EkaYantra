import { IMAGE_FAMILIES } from "@/data/fixtures";
import { Icon, type IconName } from "@/components/ui/Icon";
import type { VisualTask } from "@/types/ekayantra";

interface StatsStripProps {
  loading: boolean;
  taskCount?: number;
  experimentCount?: number;
  benchmarkTasks: VisualTask[];
}

export function StatsStrip({ loading, taskCount, experimentCount, benchmarkTasks }: StatsStripProps) {
  const confirmed = benchmarkTasks.filter(task =>
    task.answerVerification?.agreed && task.answerVerification.networkx && task.answerVerification.bfs).length;
  const missing = loading ? "…" : "—";
  const stats: [IconName, string | number, string][] = [
    ["library", taskCount ?? missing, "saved visual tasks"],
    ["generate", IMAGE_FAMILIES.length, "image families"],
    ["verify", benchmarkTasks.length ? `${confirmed} / ${benchmarkTasks.length}` : missing, "benchmark answers confirmed twice"],
    ["evaluate", experimentCount ?? missing, "saved experiments"],
  ];

  return <ul className="stats-strip" aria-label="Workspace totals">
    {stats.map(([icon, value, label]) => <li key={label}>
      <span className="stat-icon"><Icon name={icon} /></span>
      <span><strong>{value}</strong><small>{label}</small></span>
    </li>)}
  </ul>;
}
