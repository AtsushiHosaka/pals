import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { CopyButton } from "@/components/CopyButton";

describe("CopyButton", () => {
  it("copies the value and announces success", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    render(<CopyButton label="Proof strategy" value="Use induction." />);

    const status = screen.getByRole("status");
    expect(status).toHaveAttribute("aria-live", "polite");
    fireEvent.click(screen.getByRole("button", { name: "Copy Proof strategy" }));

    await waitFor(() => {
      expect(status).toHaveTextContent("Proof strategy copied to clipboard.");
    });
    expect(writeText).toHaveBeenCalledWith("Use induction.");
    expect(screen.getByRole("button", { name: "Proof strategy copied" })).toBeEnabled();
  });

  it("handles clipboard rejection and announces failure", async () => {
    const writeText = vi.fn().mockRejectedValue(new Error("Permission denied"));
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    render(<CopyButton label="OpenMath XML" value="<OMOBJ />" />);

    fireEvent.click(screen.getByRole("button", { name: "Copy OpenMath XML" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        "OpenMath XML could not be copied. Clipboard access may be unavailable."
      );
    });
    expect(screen.getByRole("button", { name: "Retry copying OpenMath XML" })).toBeEnabled();
  });

  it("handles browsers without a Clipboard API", async () => {
    vi.stubGlobal("navigator", {});
    render(<CopyButton label="OpenMath XML" value="<OMOBJ />" />);

    fireEvent.click(screen.getByRole("button", { name: "Copy OpenMath XML" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        "OpenMath XML could not be copied. Clipboard access may be unavailable."
      );
    });
    expect(screen.getByRole("button", { name: "Retry copying OpenMath XML" })).toBeEnabled();
  });
});
