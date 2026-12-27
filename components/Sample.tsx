"use client";

import { useState } from "react";
import { AnswerText } from "./ChatMessage";

const examples = [
  ["What is the EU’s Green Deal Industrial Plan?", "The **Green Deal Industrial Plan** aims to make Europe more competitive in clean technology manufacturing. The EU introduced it in **January 2023**.[1]"],
  ["What are the four priorities?", "The plan focuses on **simpler rules**, **access to funding**, **workforce training** and **resilient supply chains** for clean technology.[1]"],
];

export default function Sample() {
  const [index, setIndex] = useState(0);
  const [question, answer] = examples[index];
  return (
    <article className="sample">
      <div className="sample-head"><span>✦ &nbsp; CleanTech Desk</span> <small>Sample chat</small></div>
      <div aria-live="polite">
        <div className="animate-rise-in" key={index}>
          <div className="question">{question}</div>
          <AnswerText text={answer} citationCount={1} />
        </div>
      </div>
      <a className="source" href="https://www.pv-tech.org/a-significant-moment-for-european-solar-manufacturers-eu-unveils-green-deal-industrial-plan/" target="_blank" rel="noreferrer">
        <small>1 &nbsp; · &nbsp; PV Tech &nbsp; / &nbsp; 18 Jan 2023</small>
        EU reveals Green Deal Industrial Plan to boost clean tech ↗
      </a>
      <button onClick={() => setIndex(1-index)}>{index ? "Back to the overview" : "Explore the four priorities"}<span aria-hidden="true">→</span></button>
    </article>
  );
}
