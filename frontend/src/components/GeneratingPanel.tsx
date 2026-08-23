"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

const QUOTES = [
  "Generating your answer…",
  "Searching policies and agreements…",
  "Cross-referencing account data…",
  "Checking SOPs and entitlements…",
  "Building your support brief…",
  "Ranking sources by authority…",
];

interface Props {
  question: string;
  accountName?: string;
}

export default function GeneratingPanel({ question, accountName }: Props) {
  const [quoteIdx, setQuoteIdx] = useState(0);

  useEffect(() => {
    const id = setInterval(() => {
      setQuoteIdx((i) => (i + 1) % QUOTES.length);
    }, 2400);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="intel-panel intel-panel--loading">
      <div className="intel-titlebar">
        <div className="intel-dots">
          <span /><span /><span />
        </div>
        <div className="intel-titlebar-center">
          <span className="intel-domain">{accountName || "ParcelPilot"}</span>
          <span className="intel-title">ParcelPilot AI Assistant — Support Intelligence</span>
        </div>
        <div className="intel-live">
          <span className="intel-live-dot" />
          PROCESSING
        </div>
      </div>

      <div className="intel-loading-body">
        <Loader2 size={28} className="intel-spinner animate-spin" />
        <p className="intel-loading-quote" key={quoteIdx}>
          {QUOTES[quoteIdx]}
        </p>
        <p className="intel-loading-question">&ldquo;{question}&rdquo;</p>
        <div className="intel-loading-bar">
          <div className="intel-loading-bar-fill" />
        </div>
      </div>
    </div>
  );
}
