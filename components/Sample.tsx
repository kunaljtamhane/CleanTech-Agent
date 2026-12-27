"use client";

import { useState } from "react";
import InlineSources from "./InlineSources";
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
      <InlineSources citations={[{
        source_type: "article", title: "EU reveals Green Deal Industrial Plan to boost clean tech",
        url: "https://www.pv-tech.org/a-significant-moment-for-european-solar-manufacturers-eu-unveils-green-deal-industrial-plan/",
        domain: "pv-tech.org", date: "18 Jan 2023",
      }]} />
      <button onClick={() => setIndex(1-index)}>{index ? "Back to the overview" : "Explore the four priorities"}<span aria-hidden="true">→</span></button>
    </article>
  );
}
