import Link from "next/link";
import type { ReactNode } from "react";
import { BenchmarkHero } from "./BenchmarkHero";
import type { ExperimentRecord, VisualTask } from "@/types/ekayantra";

const variants = [
  ["original", "Original"],
  ["rearranged", "Rearranged"],
  ["essential-failure", "Essential failure"],
  ["backup-failure", "Backup route"],
] as const;

const families = [
  { id: "financial-charts", title: "Financial charts", description: "Compare values across periods." },
  { id: "table-grids", title: "Tables & schedules", description: "Read cells and find available times." },
  { id: "object-scenes", title: "Object scenes", description: "Count objects and compare positions." },
] as const;

export function BenchmarkOverview({ experiment, tasks, library, loading, unavailable, tour, children }: {
  experiment?: ExperimentRecord;
  tasks: VisualTask[];
  library: VisualTask[];
  loading: boolean;
  unavailable: boolean;
  tour?: ReactNode;
  children?: ReactNode;
}) {
  const counts = variants.map(([id, label]) => ({
    label,
    count: tasks.filter(task => task.comparison?.variant === id).length,
  }));
  const answers = ["Yes", "No"].map(label => ({
    label, count: tasks.filter(task => task.referenceAnswer === label).length,
  }));
  const setCount = new Set(tasks.map(task => task.comparison?.setIndex)).size;
  const hasIndependentChecks = tasks.length > 0 && tasks.every(task =>
    task.answerVerification?.agreed && task.answerVerification.networkx && task.answerVerification.bfs);
  const variantsPerSet = setCount && tasks.length / setCount;
  const statistics = [
    ["Frozen diagrams", tasks.length],
    ["Diagram sets", setCount],
    ["Variants per set", variantsPerSet],
    ["Independent checks", hasIndependentChecks ? 2 : "Unavailable"],
  ];
  const variantMax = Math.max(1, ...counts.map(item => item.count));
  const answerMax = Math.max(1, ...answers.map(item => item.count));

  return (
    <>
      <BenchmarkHero experiment={experiment} tasks={tasks} library={library} loading={loading} tour={tour} />
      {children}
      <section id="benchmark-overview" className="benchmark-overview" aria-label="Frozen benchmark composition">
        {experiment ? <>
          <dl className="benchmark-stats">
            {statistics.map(([label, value]) => <div className="analytics-card" key={label}>
              <dt>{label}</dt><dd>{value}</dd>
            </div>)}
          </dl>
          <header className="benchmark-section-heading">
            <div><h2>Inside the benchmark</h2><p>Four controlled variants separate layout changes from link failures.</p></div>
            {experiment && <Link href={`/experiments/${experiment.id}/investigate?view=challenge`} className="secondary-action">
              Try the judge’s challenge <span aria-hidden="true">↗</span>
            </Link>}
          </header>
          <div className="benchmark-charts">
            <figure className="analytics-card">
              <figcaption>Tasks per variant</figcaption>
              <ul className="variant-chart" aria-label="Task count by variant">
                {counts.map(({ label, count }) => <li key={label}>
                  <div className="variant-chart-column">
                    <span className="variant-chart-bar" style={{ height: `${count / variantMax * 76}%` }} aria-hidden="true" />
                    <strong>{count}</strong>
                  </div>
                  <span>{label}</span>
                </li>)}
              </ul>
            </figure>
            <figure className="analytics-card">
              <figcaption>Verified answers</figcaption>
              <ul className="answer-chart" aria-label="Reference answer counts">
                {answers.map(({ label, count }) => <li key={label}>
                  <span>{label}</span>
                  <div className="answer-chart-track" aria-hidden="true"><div style={{ width: `${count / answerMax * 100}%` }} /></div>
                  <strong>{count}</strong>
                </li>)}
              </ul>
              <p className="chart-note">Reference distribution. Always answering Yes scores {Math.round((answers[0].count / tasks.length) * 100)}% on these diagrams.</p>
            </figure>
          </div>
        </> : <p className="analytics-card" role="status">
          {loading ? "Loading the frozen benchmark…" : unavailable ? "Benchmark records are temporarily unavailable." : "No saved experiment matches the frozen benchmark manifest."}
        </p>}
      </section>
      <section className="analytics-card family-showcase" aria-labelledby="explore-families">
        <header className="page-heading">
          <h2 id="explore-families">Explore task families</h2>
          <Link href="/tasks" className="analytics-link">View all families <span aria-hidden="true">→</span></Link>
        </header>
        <div className="family-showcase-grid">
          {families.map(({ id, title, description }) => {
            const preview = library.find(task => task.family === id && task.questionImage && task.verificationStatus === "verified");
            return <Link key={id} href={`/tasks?family=${id}`} className="family-showcase-item">
              {preview?.questionImage && (
                /* eslint-disable-next-line @next/next/no-img-element */
                <img src={preview.questionImage} alt="" />
              )}
              <div><h3>{title}</h3><p>{description}</p></div>
            </Link>;
          })}
        </div>
      </section>
      <section id="benchmark-verification" className="analytics-card verification-summary">
        <div>
          <h2>How reachability is verified</h2>
          <p>In outage triage, a failed link can isolate a service or leave a working backup. The benchmark holds the devices and question fixed while changing either the layout or one link’s status.</p>
        </div>
        <div>
          <h3>NetworkX and independent BFS</h3>
          <p>Both solvers check the active links and must agree before a task is saved. Models receive the clean diagram and question. Saved proof shows a surviving route or the devices still reachable after a disconnection.</p>
          <Link href="/method" className="analytics-link">Read the method and evidence <span aria-hidden="true">→</span></Link>
        </div>
      </section>
    </>
  );
}

