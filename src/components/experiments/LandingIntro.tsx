import Image from "next/image";
import Link from "next/link";
import { ThemeToggle } from "@/components/layout/ThemeToggle";

const examples = [
  { family: "financial-charts", label: "Financial charts", artwork: "evidence-chart" },
  { family: "object-scenes", label: "Object scenes", artwork: "evidence-scene" },
  { family: "geometry-grids", label: "Geometry grids", artwork: "evidence-maze" },
];

export function LandingIntro() {

  return (
    <section id="landing" aria-labelledby="landing-title" className="evidence-landing">
      <div className="evidence-edition">
        <Image
          className="evidence-poster"
          src="/ekayantra-evidence.png"
          alt=""
          width={1672}
          height={941}
          sizes="100vw"
          preload
          unoptimized
        />

        <header className="evidence-masthead">
          <a href="#landing" className="evidence-brand">
            <span>EkaYantra</span>
          </a>
          <nav aria-label="Landing navigation" className="evidence-navigation">
            <a href="#experiments" className="evidence-experiments"><span>Experiments</span></a>
            <Link href="/tasks" className="evidence-library"><span>Task library</span></Link>
            <Link href="/method" className="evidence-method">
              <span>Method</span>
            </Link>
          </nav>
          <div className="evidence-theme"><ThemeToggle /></div>
        </header>

        <div className="evidence-intro">
          <p className="evidence-eyebrow">Visual Task Factory</p>
          <h1 id="landing-title">Can AI follow the <em>evidence?</em></h1>
          <p className="evidence-summary">
            Generate visual questions. Verify the answers. See where vision models succeed or struggle.
          </p>
          <a href="#workspace" className="evidence-explore">
            <span>Explore workspace</span><span className="evidence-arrow" aria-hidden="true">→</span>
          </a>
        </div>

        <div className="evidence-artwork" aria-hidden="true" />
        <aside className="evidence-example" aria-labelledby="landing-example">
          <h2 id="landing-example">Inside a visual test</h2>
          <p><strong>Question</strong> Can A still reach B?</p>
          <p><strong>Verified answer</strong> Yes. The backup route is intact.</p>
        </aside>

        <nav aria-label="Featured task families" className="evidence-featured">
          <h2>From the task library</h2>
          {examples.map(({ family, label, artwork }) => (
            <Link key={family} href={`/tasks?family=${family}`} className={`evidence-specimen ${artwork}`}>
              <span className="evidence-specimen-picture" aria-hidden="true" />
              <span>{label}</span>
            </Link>
          ))}
        </nav>
      </div>


    </section>
  );
}
