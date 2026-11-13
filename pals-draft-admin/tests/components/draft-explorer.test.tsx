import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { DraftExplorerView } from "@/components/DraftExplorerView";
import { continuousSquare, draftListResult } from "@/tests/fixtures/drafts";

describe("DraftExplorerView", () => {
  it("renders statement and ID rows with the active query", () => {
    render(<DraftExplorerView result={draftListResult} />);

    expect(screen.getByRole("heading", { name: "Drafts" })).toBeInTheDocument();
    expect(screen.getByText("Database online")).toBeInTheDocument();
    expect(screen.getByRole("searchbox")).toHaveValue("continuous");

    const row = screen.getByRole("row", { name: /continuous_square/i });
    expect(within(row).getByText(continuousSquare.canonicalStatement)).toBeInTheDocument();

    const results = screen.getByRole("region", { name: "Draft results" });
    expect(results).toHaveAttribute("tabindex", "0");
    expect(within(results).getByRole("table", { name: "Draft catalog" })).toBeInTheDocument();
    expect(within(results).getByRole("columnheader", { name: "Open draft" })).toBeInTheDocument();
  });

  it("states that the connected database returned no rows", () => {
    render(
      <DraftExplorerView
        result={{
          ...draftListResult,
          drafts: [],
          total: 0
        }}
      />
    );
    const emptyState = screen.getByRole("heading", { name: "No drafts found" }).closest("section");
    expect(emptyState).toHaveAttribute("aria-live", "polite");
    expect(screen.getByText(/connected database returned no rows/i)).toBeInTheDocument();
  });

  it("[PFI-DA-006, AC-DA-005] keeps list controls keyboard reachable", async () => {
    const user = userEvent.setup();
    render(<DraftExplorerView result={draftListResult} />);

    await user.tab();
    expect(screen.getByRole("searchbox")).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "Apply" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("link", { name: "Reset" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("region", { name: "Draft results" })).toHaveFocus();
    await user.tab();
    const statementLink = screen.getByRole("link", { name: continuousSquare.canonicalStatement });
    expect(statementLink).toHaveFocus();
    expect(statementLink).toHaveAttribute("href", expect.stringContaining("/drafts/continuous_square"));
  });

  it("preserves mixed Unicode code points and applies automatic direction", () => {
    const canonicalStatement = "日本語 e\u0301 אבג \u{1D11E}";
    render(
      <DraftExplorerView
        result={{
          ...draftListResult,
          drafts: [{ id: "unicode_draft", canonicalStatement }],
          total: 1
        }}
      />
    );

    const link = screen.getByRole("link", { name: canonicalStatement });
    expect(link.textContent).toBe(canonicalStatement);
    expect(link).toHaveAttribute("dir", "auto");
  });

  it("[PFI-DA-006, AC-DA-005] preserves an empty stored canonical statement without substitution", () => {
    render(
      <DraftExplorerView
        result={{
          ...draftListResult,
          drafts: [{ id: "empty_statement", canonicalStatement: "" }],
          total: 1
        }}
      />
    );

    const row = screen.getByRole("row", { name: /empty_statement/i });
    const [statementLink] = within(row).getAllByRole("link");
    expect(statementLink.textContent).toBe("");
    expect(statementLink).toHaveAttribute("dir", "auto");
    expect(within(row).queryByText("Untitled draft")).not.toBeInTheDocument();
  });
});
