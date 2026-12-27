"use client";

import { useState } from "react";
import type { Citation } from "@/lib/types";

function articleUrl(raw: string) {
  try {
    const url = new URL(raw);
    if (!["https:", "http:"].includes(url.protocol) || url.username || url.password) return null;
    return url;
  } catch {
    return null;
  }
}

function SourceCard({ citation, number }: { citation: Citation; number: number }) {
  const [failed, setFailed] = useState(false);
  const url = articleUrl(citation.url);
  const domain = url?.hostname.replace(/^www\./, "") || citation.domain || "Archive";
  // Only request screenshots for public article paths. Never forward query strings or fragments.
  const preview = url && !url.port && !url.search && /\.[a-z]{2,}$/i.test(domain)
    && !/\.(local|internal|localhost|test|invalid|lan)$/i.test(domain)
    ? "https://image.thum.io/get/width/320/crop/800/noanimate/" + url.origin + url.pathname
    : null;
  const body = <>
    <span className="thumbnail" aria-hidden="true">
      {preview && !failed ? (
        <img src={preview} loading="lazy" decoding="async" referrerPolicy="no-referrer"
          alt="" width="96" height="68" onError={() => setFailed(true)} />
      ) : domain.slice(0, 1).toUpperCase()}
    </span>
    <span className="min-w-0 flex-1">
      <span className="flex items-center gap-1.5 text-xs">
        <b>{number}</b><span className="truncate">{domain}</span>
        {url && <span className="ml-auto" aria-hidden="true">↗</span>}
      </span>
      <span className="mt-1 line-clamp-2 text-sm leading-snug font-medium">{citation.title}</span>
      {citation.date && !["n.d.", "N/A"].includes(citation.date) &&
        <span className="mt-1 block text-xs opacity-80">{citation.date}</span>}
    </span>
  </>;
  return <li>{url
    ? <a className="source-card" href={url.href} target="_blank" rel="noopener noreferrer">{body}</a>
    : <div className="source-card">{body}</div>}</li>;
}

export default function InlineSources({ citations }: { citations: Citation[] }) {
  const [all, setAll] = useState(false);
  if (!citations.length) return null;
  return (
    <section aria-label="Sources for this answer" className="inline-sources">
      <div className="mb-2 flex items-center justify-between text-xs font-medium">
        <span>{citations.length} {citations.length === 1 ? "source" : "sources"}</span>
        {citations.length > 2 && <button type="button" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? "Show fewer ↑" : "Show all " + citations.length + " ↓"}
        </button>}
      </div>
      <ol>{(all ? citations : citations.slice(0, 2)).map((citation, i) =>
        <SourceCard key={i + citation.url} citation={citation} number={i+1} />
      )}</ol>
    </section>
  );
}
