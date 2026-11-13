import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { DraftDetailView } from "@/components/DraftDetailView";
import { continuousSquare, rankNullity } from "@/tests/fixtures/drafts";

describe("DraftDetailView", () => {
  it("formats OpenMath XML and exposes its semantic structure", async () => {
    const user = userEvent.setup();
    render(<DraftDetailView backHref="/drafts?q=continuous" draft={continuousSquare} />);

    expect(
      screen.getByRole("heading", { name: "Prove that the square function is continuous." })
    ).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Meaning" })).toHaveAttribute(
      "aria-selected",
      "true"
    );
    expect(screen.getByLabelText("OpenMath meaning")).toHaveTextContent("f = x2");

    await user.click(screen.getByRole("tab", { name: "XML" }));

    const formattedXml = screen.getByLabelText("Formatted OpenMath XML");
    expect(formattedXml.textContent).toContain("\n  <OMA>");

    await user.click(screen.getByRole("tab", { name: "Structure" }));

    expect(screen.getByRole("tab", { name: "Structure" })).toHaveAttribute(
      "aria-selected",
      "true"
    );
    expect(screen.getByLabelText("OpenMath structure")).toBeInTheDocument();
    expect(screen.getByText("relation1:eq")).toBeInTheDocument();
    expect(screen.getByText("f")).toBeInTheDocument();
    expect(screen.getByText(/Express x² as x · x/)).toBeInTheDocument();
    expect(screen.getByText(/The identity function/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Drafts" })).toHaveAttribute(
      "href",
      "/drafts?q=continuous"
    );
  });

  it("makes missing OpenMath explicit", () => {
    render(<DraftDetailView backHref="/drafts" draft={rankNullity} />);
    expect(screen.getByText("No OpenMath XML stored.")).toBeInTheDocument();
  });

  it("[PFI-DA-006, AC-DA-005] keeps the detail return link keyboard reachable", async () => {
    const user = userEvent.setup();
    render(<DraftDetailView backHref="/drafts?q=continuous" draft={continuousSquare} />);

    await user.tab();
    const returnLink = screen.getByRole("link", { name: "Drafts" });
    expect(returnLink).toHaveFocus();
    expect(returnLink).toHaveAttribute("href", "/drafts?q=continuous");
  });

  it("preserves mixed Unicode in every human-readable field with dir=auto", () => {
    const mixed = "日本語 e\u0301 אבג \u{1D11E}";
    render(
      <DraftDetailView
        backHref="/drafts"
        draft={{
          ...continuousSquare,
          canonicalStatement: mixed,
          proofStrategy: mixed,
          sketchSteps: [mixed]
        }}
      />
    );

    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(mixed);
    expect(screen.getByRole("heading", { level: 1 })).toHaveAttribute("dir", "auto");
    const matching = screen.getAllByText(mixed);
    expect(matching).toHaveLength(3);
    for (const element of matching) {
      expect(element.textContent).toBe(mixed);
      expect(element).toHaveAttribute("dir", "auto");
    }
  });

  it("[PFI-DA-006, AC-DA-005] preserves an empty stored canonical statement without substitution", () => {
    render(
      <DraftDetailView
        backHref="/drafts"
        draft={{ ...continuousSquare, canonicalStatement: "", proofStrategy: "" }}
      />
    );

    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading.textContent).toBe("");
    expect(heading).toHaveAttribute("dir", "auto");
    expect(screen.queryByText("Untitled draft")).not.toBeInTheDocument();

    const strategySection = screen.getByRole("heading", { name: "Strategy" }).closest("section");
    const strategy = strategySection?.querySelector(".proseBlock p");
    expect(strategy?.textContent).toBe("");
    expect(strategy).toHaveAttribute("dir", "auto");
    expect(screen.queryByText("No proof strategy stored.")).not.toBeInTheDocument();
  });
});
