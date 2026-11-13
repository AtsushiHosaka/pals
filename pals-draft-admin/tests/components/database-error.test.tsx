import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { DatabaseErrorPanel } from "@/components/DatabaseErrorPanel";

describe("DatabaseErrorPanel", () => {
  it("shows only the fixed content-free issue projection", () => {
    render(
      <DatabaseErrorPanel
        issue={{
          correlation_id: "7ba7d250-3046-47be-aed5-00f47ad86f65",
          kind: "schema",
          title: "Draft schema is not ready",
          message:
            "Draft inspection is unavailable until the catalog contract is restored."
        }}
        retryHref="/drafts"
      />
    );

    expect(screen.getByRole("alert")).toHaveTextContent("Draft schema is not ready");
    expect(screen.getByText("7ba7d250-3046-47be-aed5-00f47ad86f65")).toBeInTheDocument();
    expect(screen.queryByText(/openmath_xml|embedding|column/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/continuous_square/i)).not.toBeInTheDocument();
  });

  it.each([
    ["configuration", "Database configuration required", "Draft inspection is not configured."],
    ["connection", "Database unavailable", "Draft inspection is temporarily unavailable."],
    [
      "schema",
      "Draft schema is not ready",
      "Draft inspection is unavailable until the catalog contract is restored."
    ],
    ["query", "Database request failed", "The draft database could not be read."]
  ] as const)("renders the fixed %s alert", async (kind, title, message) => {
    const user = userEvent.setup();
    render(
      <DatabaseErrorPanel
        issue={{
          correlation_id: "7ba7d250-3046-47be-aed5-00f47ad86f65",
          kind,
          title,
          message
        }}
        retryHref="/drafts"
      />
    );

    expect(screen.getByRole("alert")).toHaveAccessibleName(title);
    expect(screen.getByRole("alert")).toHaveTextContent(message);
    await user.tab();
    const retry = screen.getByRole("link", { name: "Retry" });
    expect(retry).toHaveFocus();
  });
});
