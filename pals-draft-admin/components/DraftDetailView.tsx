import { ArrowLeft, FileCode2 } from "lucide-react";
import Link from "next/link";

import { OpenMathViewer } from "@/components/OpenMathViewer";
import type { DraftDetail } from "@/lib/drafts/types";

interface DraftDetailViewProps {
  backHref: string;
  draft: DraftDetail;
}

export function DraftDetailView({ backHref, draft }: DraftDetailViewProps) {
  return (
    <main className="pageShell detailPage">
      <Link className="backLink" href={backHref}>
        <ArrowLeft aria-hidden="true" size={16} />
        Drafts
      </Link>

      <header className="detailHeader">
        <div>
          <p className="eyebrow">{draft.id}</p>
          <h1 dir="auto">{draft.canonicalStatement}</h1>
        </div>
      </header>

      <section className="detailSection" aria-labelledby="xml-heading">
        <div className="sectionHeading">
          <FileCode2 aria-hidden="true" size={18} />
          <div>
            <p className="eyebrow">Semantic statement</p>
            <h2 id="xml-heading">OpenMath</h2>
          </div>
        </div>
        <OpenMathViewer value={draft.openMathXml || null} />
      </section>

      <section className="detailSection" aria-labelledby="strategy-heading">
        <div className="sectionHeading">
          <div>
            <p className="eyebrow">Draft method</p>
            <h2 id="strategy-heading">Strategy</h2>
          </div>
        </div>
        <div className="proseBlock">
          <p dir="auto">{draft.proofStrategy}</p>
        </div>
      </section>

      <section className="detailSection" aria-labelledby="steps-heading">
        <div className="sectionHeading">
          <div>
            <p className="eyebrow">Structure</p>
            <h2 id="steps-heading">Sketch steps</h2>
          </div>
        </div>
        {draft.sketchSteps.length > 0 ? (
          <ol className="stepList">
            {draft.sketchSteps.map((step, index) => (
              <li key={`${index}-${step}`} dir="auto">
                {step}
              </li>
            ))}
          </ol>
        ) : (
          <p className="mutedText">No sketch steps stored.</p>
        )}
      </section>
    </main>
  );
}
