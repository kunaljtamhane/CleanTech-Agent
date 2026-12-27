import { redirect } from "next/navigation";
import { auth } from "@/auth";
import SignInButton from "@/components/SignInButton";
import Sample from "@/components/Sample";

export const dynamic = "force-dynamic";

export default async function LandingPage() {
  if (await auth()) redirect("/chat");
  return (
    <div className="landing">
      <svg className="terrain" viewBox="0 0 1440 880" preserveAspectRatio="none" aria-hidden="true">
        {Array.from({length: 62}, (_, i) => (
          <path key={i} d={`M-20 ${420+i*9} C330 ${800+i*5} 500 ${880-i*7} 910 ${520+i*7} S1250 ${-140+i*14} 1500 ${220+i*9}`} />
        ))}
      </svg>
      <header>
        <div className="wordmark">
          <svg width="34" height="34" viewBox="0 0 36 36" fill="none" aria-hidden="true">
            {[0,45,90,135].map(a => <ellipse key={a} cx="18" cy="18" rx="7" ry="17" transform={`rotate(${a} 18 18)`} stroke="#c6fb98" strokeWidth="1.5"/>)}
          </svg>
          CleanTech Desk
        </div>
        <a href="#guide">How it works ↓</a>
      </header>
      <main>
        <section className="intro">
          <div>
            <p className="kicker">Clean energy research</p>
            <h1>Ask a question.<br/><em>Trace the answer.</em></h1>
            <p className="description">Explore clean technology and climate policy across 20,000+ news articles. Follow each citation back to the reporting behind it.</p>
            <SignInButton />
          </div>
          <Sample />
        </section>
        <section id="guide" aria-label="How it works">
          <div><span>01</span><h2>Ask in plain language</h2><p>Compare geothermal projects, explore solar technology or follow a policy decision.</p></div>
          <div><span>02</span><h2>Check the evidence</h2><p>Match the numbers in an answer to articles in the sources panel. Open the original reporting in one click.</p></div>
          <div><span>03</span><h2>Pick up where you left off</h2><p>Sign back in to revisit your saved conversations and ask follow-up questions.</p></div>
        </section>
      </main>
      <footer>CleanTech Desk &nbsp; · &nbsp; Research archive from the Cleantech Media dataset by Anacode</footer>
    </div>
  );
}
