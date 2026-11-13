"use client";

import { BookOpen, Code2, ListTree } from "lucide-react";
import type { KeyboardEvent } from "react";
import { useId, useMemo, useState } from "react";

import { CopyButton } from "@/components/CopyButton";
import {
  type OpenMathMeaning,
  type OpenMathNode,
  presentOpenMath
} from "@/lib/openmath/presentation";

interface OpenMathViewerProps {
  value: string | null;
}

type ViewMode = "meaning" | "structure" | "xml";

export function OpenMathViewer({ value }: OpenMathViewerProps) {
  const [mode, setMode] = useState<ViewMode>("meaning");
  const tabId = useId();
  const presentation = useMemo(() => (value ? presentOpenMath(value) : null), [value]);

  if (!value || !presentation) {
    return (
      <section className="openMathViewer" aria-label="OpenMath viewer">
        <header className="openMathViewerHeader">
          <div>
            <h3>OpenMath representation</h3>
            <span>XML</span>
          </div>
        </header>
        <p className="emptyCode">No OpenMath XML stored.</p>
      </section>
    );
  }

  const meaningTabId = `${tabId}-meaning-tab`;
  const xmlTabId = `${tabId}-xml-tab`;
  const structureTabId = `${tabId}-structure-tab`;
  const panelId = `${tabId}-panel`;
  const meaningAvailable = presentation.meaning !== null;
  const structureAvailable = presentation.nodes.length > 0;
  const activeMode = mode === "meaning" && !meaningAvailable
    ? "xml"
    : mode === "structure" && !structureAvailable
      ? "xml"
      : mode;
  const availableModes: ViewMode[] = [
    ...(meaningAvailable ? ["meaning" as const] : []),
    ...(structureAvailable ? ["structure" as const] : []),
    "xml"
  ];

  function tabIdFor(viewMode: ViewMode) {
    if (viewMode === "meaning") return meaningTabId;
    if (viewMode === "structure") return structureTabId;
    return xmlTabId;
  }

  function selectAdjacentTab(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    const direction = event.key === "ArrowRight" ? 1 : -1;
    const currentIndex = availableModes.indexOf(activeMode);
    const nextMode = availableModes[
      (currentIndex + direction + availableModes.length) % availableModes.length
    ];
    if (!nextMode) return;
    setMode(nextMode);
    const nextId = tabIdFor(nextMode);
    window.requestAnimationFrame(() => document.getElementById(nextId)?.focus());
  }

  return (
    <section className="openMathViewer" aria-label="OpenMath viewer">
      <header className="openMathViewerHeader">
        <div className="openMathViewerTitle">
          <h3>OpenMath representation</h3>
          <span>
            {activeMode === "meaning" ? "READING" : activeMode === "structure" ? "TREE" : "XML"}
          </span>
        </div>
        <div className="openMathViewerActions">
          <div
            aria-label="OpenMath view"
            className="openMathTabs"
            onKeyDown={selectAdjacentTab}
            role="tablist"
          >
            <button
              aria-controls={panelId}
              aria-selected={activeMode === "meaning"}
              className={activeMode === "meaning" ? "active" : undefined}
              disabled={!meaningAvailable}
              id={meaningTabId}
              onClick={() => setMode("meaning")}
              role="tab"
              tabIndex={activeMode === "meaning" ? 0 : -1}
              type="button"
            >
              <BookOpen aria-hidden="true" size={14} />
              Meaning
            </button>
            <button
              aria-controls={panelId}
              aria-selected={activeMode === "structure"}
              className={activeMode === "structure" ? "active" : undefined}
              disabled={!structureAvailable}
              id={structureTabId}
              onClick={() => setMode("structure")}
              role="tab"
              tabIndex={activeMode === "structure" ? 0 : -1}
              type="button"
            >
              <ListTree aria-hidden="true" size={14} />
              Structure
            </button>
            <button
              aria-controls={panelId}
              aria-selected={activeMode === "xml"}
              className={activeMode === "xml" ? "active" : undefined}
              id={xmlTabId}
              onClick={() => setMode("xml")}
              role="tab"
              tabIndex={activeMode === "xml" ? 0 : -1}
              type="button"
            >
              <Code2 aria-hidden="true" size={14} />
              XML
            </button>
          </div>
          <CopyButton label="OpenMath XML" value={value} />
        </div>
      </header>

      {presentation.error ? (
        <p className="openMathParseError" role="alert">
          {presentation.truncated
            ? "XML exceeds the safe display limit. A bounded preview is shown; copy retains the stored value."
            : "XML could not be parsed. The stored value is shown unchanged."}
        </p>
      ) : null}

      <div
        aria-labelledby={tabIdFor(activeMode)}
        className="openMathPanel"
        id={panelId}
        role="tabpanel"
      >
        {activeMode === "meaning" && presentation.meaning ? (
          <OpenMathMeaningView meaning={presentation.meaning} />
        ) : activeMode === "xml" ? (
          <pre aria-label="Formatted OpenMath XML" className="openMathXml" tabIndex={0}>
            <code>{presentation.formattedXml}</code>
          </pre>
        ) : (
          <div aria-label="OpenMath structure" className="openMathStructure" tabIndex={0}>
            <OpenMathTree depth={0} nodes={presentation.nodes} />
          </div>
        )}
      </div>
    </section>
  );
}

function OpenMathMeaningView({ meaning }: { meaning: OpenMathMeaning }) {
  const headingId = useId();
  const assumptionsHeadingId = `${headingId}-assumptions`;
  const conclusionHeadingId = `${headingId}-conclusion`;
  return (
    <div aria-label="OpenMath meaning" className="openMathMeaning" tabIndex={0}>
      {meaning.typeContext.length > 0 ? (
        <section aria-label="Type context" className="openMathTypeContext">
          <h4>Type context</h4>
          <dl>
            {meaning.typeContext.map((binding) => (
              <div key={`${binding.expression}-${binding.type}`}>
                <dt><code>{binding.expression}</code></dt>
                <dd><code>{binding.type}</code></dd>
              </div>
            ))}
          </dl>
        </section>
      ) : null}
      {meaning.quantifier ? (
        <div className="openMathQuantifier">
          <span>Scope</span>
          <p>{meaning.quantifier}</p>
        </div>
      ) : null}
      <div
        className={meaning.assumptions.length > 0 ? "openMathMeaningGrid" : "openMathMeaningGrid conclusionOnly"}
      >
        {meaning.assumptions.length > 0 ? (
          <section aria-labelledby={assumptionsHeadingId}>
            <h4 id={assumptionsHeadingId}>Assumptions</h4>
            <ol>
              {meaning.assumptions.map((assumption, index) => (
                <li key={`${index}-${assumption}`}>{assumption}</li>
              ))}
            </ol>
          </section>
        ) : null}
        <section aria-labelledby={conclusionHeadingId}>
          <h4 id={conclusionHeadingId}>Conclusion</h4>
          <p className="openMathConclusion">{meaning.conclusion}</p>
        </section>
      </div>
      <div className="openMathFormula">
        <span>Formal reading</span>
        <code>{meaning.formula}</code>
      </div>
    </div>
  );
}

function OpenMathTree({ depth, nodes }: { depth: number; nodes: OpenMathNode[] }) {
  return (
    <ol className="openMathTree">
      {nodes.map((node, index) => {
        const row = (
          <div className="openMathTreeRow">
            <span className="openMathNodeType">{node.type}</span>
            <code>{node.label}</code>
            <span className="openMathTag">{node.tag}</span>
            {node.detail ? <span className="openMathNodeDetail">{node.detail}</span> : null}
          </div>
        );
        return (
          <li key={`${node.tag}-${node.label}-${index}`}>
            {node.children.length > 0 ? (
              <details open={depth < 2}>
                <summary>{row}</summary>
                <OpenMathTree depth={depth + 1} nodes={node.children} />
              </details>
            ) : (
              row
            )}
          </li>
        );
      })}
    </ol>
  );
}
