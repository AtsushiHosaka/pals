import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { OpenMathViewer } from "@/components/OpenMathViewer";

const VALID_XML =
  '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMBIND><OMS cd="quant1" name="forall"/><OMBVAR><OMV name="S"/><OMV name="f"/></OMBVAR><OMA><OMS cd="logic1" name="implies"/><OMA><OMS cd="logic1" name="and"/><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="compact"/><OMV name="S"/></OMA><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="continuous_on"/><OMV name="S"/><OMV name="f"/></OMA></OMA><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="compact"/><OMA><OMS cd="set1" name="map"/><OMV name="f"/><OMV name="S"/></OMA></OMA></OMA></OMBIND></OMOBJ>';

describe("OpenMathViewer", () => {
  it("switches views with keyboard arrow navigation", async () => {
    const user = userEvent.setup();
    render(<OpenMathViewer value={VALID_XML} />);
    const meaningTab = screen.getByRole("tab", { name: "Meaning" });

    const typeContext = screen.getByRole("region", { name: "Type context" });
    expect(within(typeContext).getByText("S")).toBeInTheDocument();
    expect(within(typeContext).getByText("Set α")).toBeInTheDocument();
    expect(within(typeContext).getByText("α → β")).toBeInTheDocument();

    meaningTab.focus();
    await user.keyboard("{ArrowRight}");

    const structureTab = screen.getByRole("tab", { name: "Structure" });
    await waitFor(() => expect(structureTab).toHaveFocus());
    expect(structureTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("OpenMath structure")).toBeInTheDocument();
  });

  it("keeps malformed XML copyable while disabling its structure", () => {
    render(<OpenMathViewer value="<OMOBJ><OMA></OMOBJ>" />);

    expect(screen.getByRole("alert")).toHaveTextContent("XML could not be parsed");
    expect(screen.getByRole("tab", { name: "Meaning" })).toBeDisabled();
    expect(screen.getByRole("tab", { name: "Structure" })).toBeDisabled();
    expect(screen.getByRole("tab", { name: "XML" })).toHaveAttribute(
      "aria-selected",
      "true"
    );
    expect(screen.getByLabelText("Formatted OpenMath XML")).toHaveTextContent(
      "<OMOBJ><OMA></OMOBJ>"
    );
    expect(screen.getByRole("button", { name: "Copy OpenMath XML" })).toBeEnabled();
  });
});
