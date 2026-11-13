import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { DraftExplorerView } from "@/components/DraftExplorerView";
import { draftListResult } from "@/tests/fixtures/drafts";

describe("Draft registry operator story", () => {
  it("lets an operator refine the current database view", async () => {
    const user = userEvent.setup();
    render(<DraftExplorerView result={draftListResult} />);

    const search = screen.getByRole("searchbox");
    await user.clear(search);
    await user.type(search, "rank nullity");

    expect(search).toHaveValue("rank nullity");
    expect(screen.getByRole("button", { name: "Apply" })).toBeEnabled();
    expect(screen.getByRole("link", { name: "Reset" })).toHaveAttribute("href", "/drafts");
  });

  it("makes the result set keyboard-focusable", () => {
    render(<DraftExplorerView result={draftListResult} />);

    const results = screen.getByRole("region", { name: "Draft results" });
    results.focus();

    expect(results).toHaveFocus();
  });

  it("clears uncontrolled filter controls when navigation resets the filters", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<DraftExplorerView result={draftListResult} />);

    const search = screen.getByRole("searchbox");
    await user.clear(search);
    await user.type(search, "rank nullity");

    rerender(
      <DraftExplorerView
        result={{
          ...draftListResult,
          filters: { page: 1, query: "" }
        }}
      />
    );

    expect(screen.getByRole("searchbox")).toHaveValue("");
    expect(screen.queryByRole("link", { name: "Reset" })).not.toBeInTheDocument();
  });
});
