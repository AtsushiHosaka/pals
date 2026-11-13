import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import GlobalError from "@/app/error";
import NotFound from "@/app/not-found";
import { Pagination } from "@/components/Pagination";

describe("navigation states", () => {
  it("preserves filters in pagination links and reports the current row range", () => {
    render(
      <Pagination
        filters={{
          page: 2,
          query: "rank nullity"
        }}
        pageSize={25}
        total={80}
      />
    );

    expect(screen.getByText("26-50 of 80")).toBeInTheDocument();
    expect(screen.getByText("Page 2 of 4")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Previous" })).toHaveAttribute(
      "href",
      "/drafts?q=rank+nullity"
    );
    expect(screen.getByRole("link", { name: "Next" })).toHaveAttribute(
      "href",
      "/drafts?q=rank+nullity&page=3"
    );
  });

  it("does not expose invalid pagination links for an empty result", () => {
    render(
      <Pagination
        filters={{ page: 1, query: "" }}
        pageSize={25}
        total={0}
      />
    );

    expect(screen.getByText("0-0 of 0")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Previous" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Next" })).not.toBeInTheDocument();
  });

  it("lets the operator retry a global render error", () => {
    const reset = vi.fn();
    render(<GlobalError reset={reset} />);

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "This view could not be rendered"
    );
    expect(reset).toHaveBeenCalledOnce();
  });

  it("renders a dedicated draft 404 with a list return link", async () => {
    const user = userEvent.setup();
    render(<NotFound />);

    expect(screen.getByRole("alert")).toHaveAccessibleName("Draft not found");
    expect(screen.getByRole("heading", { name: "Draft not found" })).toBeInTheDocument();
    expect(screen.getByText("404")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Return to drafts" })).toHaveAttribute(
      "href",
      "/drafts"
    );
    await user.tab();
    const returnLink = screen.getByRole("link", { name: "Return to drafts" });
    expect(returnLink).toHaveFocus();
  });
});
