import type { Message } from "@/lib/types";

export function AnswerText({ text, citationCount }: { text: string; citationCount: number }) {
  function citations(value: string) {
    return value.split(/(\[\d+\])/g).map((part, index) => {
      if (index % 2 === 0) return part;
      const n = Number(part.slice(1, -1));
      const valid = n >= 1 && n <= citationCount;
      return (
        <sup key={index} className={valid
          ? "mx-0.5 rounded-sm bg-amber-dim px-1 py-0.5 text-[0.7em] font-medium text-petrol"
          : "mx-0.5 text-[0.7em] text-muted"}>
          {n}
        </sup>
      );
    });
  }

  return (
    <p className="whitespace-pre-wrap leading-relaxed">
      {text.split(/(\*\*[^\n]+?\*\*)/g).map((part, index) => index % 2
        ? <strong className="font-bold" key={index}>{citations(part.slice(2, -2))}</strong>
        : citations(part))}
    </p>
  );
}

export default function ChatMessageView({
  message,
  pending,
}: {
  message: Message;
  pending?: boolean;
}) {
  const isUser = message.role === "user";

  return (
    <div className={isUser ? "animate-rise-in bubble" : "animate-rise-in reply"}>
      <div className="flex items-baseline gap-2 text-xs text-muted">
        <span className="font-medium text-ink">{isUser ? "You" : "CleanTech Desk"}</span>
      </div>

      <div className="mt-1.5 text-[15px] text-ink">
        {pending ? (
          <div className="flex items-center gap-1 py-1 text-muted">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-petrol" />
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-petrol [animation-delay:120ms]" />
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-petrol [animation-delay:240ms]" />
          </div>
        ) : isUser ? (
          <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>
        ) : message.blocked ? (
          <div className="rounded-sm border-l-2 border-clay bg-clay-dim/40 py-2 pl-3 text-ink">
            <AnswerText text={message.content} citationCount={0} />
          </div>
        ) : (
          <AnswerText text={message.content} citationCount={message.citations?.length ?? 0} />
        )}
      </div>
    </div>
  );
}
