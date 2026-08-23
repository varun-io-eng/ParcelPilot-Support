"use client";

import ReactMarkdown from "react-markdown";

export default function AnswerMarkdown({ content }: { content: string }) {
  return (
    <ReactMarkdown
      className="chat-prose answer-markdown"
      components={{
        h1: ({ children }) => <p className="answer-md-lead">{children}</p>,
        h2: ({ children }) => <h3 className="answer-md-heading">{children}</h3>,
        h3: ({ children }) => <h4 className="answer-md-subheading">{children}</h4>,
        p: ({ children }) => <p className="answer-md-p">{children}</p>,
        ul: ({ children }) => <ul className="answer-md-list">{children}</ul>,
        ol: ({ children }) => <ol className="answer-md-list answer-md-list--ordered">{children}</ol>,
        li: ({ children }) => <li className="answer-md-li">{children}</li>,
        strong: ({ children }) => <strong className="answer-md-strong">{children}</strong>,
        table: () => null,
        thead: () => null,
        tbody: () => null,
        tr: () => null,
        th: () => null,
        td: () => null,
      }}
    >
      {content}
    </ReactMarkdown>
  );
}
