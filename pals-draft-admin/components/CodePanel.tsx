import { CopyButton } from "@/components/CopyButton";

interface CodePanelProps {
  emptyLabel: string;
  language: "lean" | "xml";
  title: string;
  value: string | null;
}

export function CodePanel({ emptyLabel, language, title, value }: CodePanelProps) {
  return (
    <section className="codePanel" aria-label={title}>
      <header className="codePanelHeader">
        <div>
          <h3>{title}</h3>
          <span>{language.toUpperCase()}</span>
        </div>
        {value ? <CopyButton label={title} value={value} /> : null}
      </header>
      {value ? (
        <pre>
          <code>{value}</code>
        </pre>
      ) : (
        <p className="emptyCode">{emptyLabel}</p>
      )}
    </section>
  );
}
