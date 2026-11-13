import { describe, expect, it } from "vitest";

import { presentOpenMath } from "@/lib/openmath/presentation";

describe("presentOpenMath", () => {
  it("pretty-prints XML and derives an ordered semantic tree", () => {
    const presentation = presentOpenMath(
      '<OMOBJ xmlns="http://www.openmath.org/OpenMath" version="2.0"><OMA><OMS cd="arith1" name="power"/><OMV name="x"/><OMI>2</OMI></OMA></OMOBJ>'
    );

    expect(presentation.error).toBeNull();
    expect(presentation.truncated).toBe(false);
    expect(presentation.formattedXml).toContain("\n  <OMA>\n");
    expect(presentation.nodes[0]).toMatchObject({
      label: "Object",
      tag: "OMOBJ",
      type: "Root"
    });
    expect(presentation.nodes[0]?.children[0]?.children).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ label: "arith1:power", type: "Symbol" }),
        expect.objectContaining({ label: "x", type: "Variable" }),
        expect.objectContaining({ label: "2", type: "Integer" })
      ])
    );
    expect(presentation.meaning).toBeNull();
  });

  it("reads quantified compact-image OpenMath as assumptions and a conclusion", () => {
    const xml = '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMBIND><OMS cd="quant1" name="forall"/><OMBVAR><OMV name="S"/><OMV name="f"/></OMBVAR><OMA><OMS cd="logic1" name="implies"/><OMA><OMS cd="logic1" name="and"/><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="compact"/><OMV name="S"/></OMA><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="continuous_on"/><OMV name="S"/><OMV name="f"/></OMA></OMA><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="compact"/><OMA><OMS cd="set1" name="map"/><OMV name="f"/><OMV name="S"/></OMA></OMA></OMA></OMBIND></OMOBJ>';

    expect(presentOpenMath(xml).meaning).toEqual({
      assumptions: ["S is compact", "f is continuous on S"],
      conclusion: "f(S) is compact",
      formula: "∀ S, f, Compact(S) ∧ ContinuousOn(S, f) ⟹ Compact(f(S))",
      quantifier: "For all S and f",
      typeContext: [
        { expression: "S", type: "Set α" },
        { expression: "f", type: "α → β" },
        { expression: "α, β (implicit)", type: "types equipped with topologies" }
      ]
    });
  });

  it("reads rank-nullity typing assumptions without inventing them", () => {
    const xml = '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMBIND><OMS cd="quant1" name="forall"/><OMBVAR><OMV name="A"/></OMBVAR><OMA><OMS cd="logic1" name="implies"/><OMA><OMS cd="logic1" name="and"/><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="linear_map"/><OMV name="A"/></OMA><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="finite_dimensional"/><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="domain"/><OMV name="A"/></OMA></OMA></OMA><OMA><OMS cd="relation1" name="eq"/><OMA><OMS cd="arith1" name="plus"/><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="rank"/><OMV name="A"/></OMA><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="nullity"/><OMV name="A"/></OMA></OMA><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="dimension"/><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="domain"/><OMV name="A"/></OMA></OMA></OMA></OMA></OMBIND></OMOBJ>';

    expect(presentOpenMath(xml).meaning).toEqual({
      assumptions: ["A is a linear map", "domain(A) is finite-dimensional"],
      conclusion: "rank(A) + nullity(A) = dim(domain(A))",
      formula: "∀ A, LinearMap(A) ∧ FiniteDimensional(domain(A)) ⟹ rank(A) + nullity(A) = dim(domain(A))",
      quantifier: "For all A",
      typeContext: [
        { expression: "A", type: "linear map" },
        { expression: "domain(A)", type: "finite-dimensional space" }
      ]
    });
  });

  it("derives real and natural-number variable types from the OpenMath domain", () => {
    const xml = '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMBIND><OMS cd="quant1" name="forall"/><OMBVAR><OMV name="n"/></OMBVAR><OMA><OMS cd="logic1" name="implies"/><OMA><OMS cd="set1" name="in"/><OMV name="n"/><OMS cd="setname1" name="N"/></OMA><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="continuous_on"/><OMS cd="setname1" name="R"/><OMBIND><OMS cd="fns1" name="lambda"/><OMBVAR><OMV name="x"/></OMBVAR><OMA><OMS cd="arith1" name="power"/><OMV name="x"/><OMV name="n"/></OMA></OMBIND></OMA></OMA></OMBIND></OMOBJ>';

    expect(presentOpenMath(xml).meaning?.typeContext).toEqual([
      { expression: "n", type: "ℕ" },
      { expression: "x", type: "ℝ" }
    ]);
  });

  it("omits type context when variable shadowing makes display names ambiguous", () => {
    const xml = '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMBIND><OMS cd="quant1" name="forall"/><OMBVAR><OMV name="x"/></OMBVAR><OMA><OMS cd="logic1" name="implies"/><OMA><OMS cd="set1" name="in"/><OMV name="x"/><OMS cd="setname1" name="R"/></OMA><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="continuous_on"/><OMS cd="setname1" name="R"/><OMBIND><OMS cd="fns1" name="lambda"/><OMBVAR><OMV name="x"/></OMBVAR><OMV name="x"/></OMBIND></OMA></OMA></OMBIND></OMOBJ>';

    expect(presentOpenMath(xml).meaning?.typeContext).toEqual([]);
  });

  it("renders nested arithmetic with unambiguous, minimal parentheses", () => {
    const xml = '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMA><OMS cd="relation1" name="eq"/><OMA><OMS cd="arith1" name="divide"/><OMV name="x"/><OMA><OMS cd="arith1" name="plus"/><OMA><OMS cd="arith1" name="power"/><OMV name="x"/><OMI>2</OMI></OMA><OMS cd="alg1" name="one"/></OMA></OMA><OMA><OMS cd="arith1" name="power"/><OMA><OMS cd="arith1" name="plus"/><OMV name="x"/><OMS cd="alg1" name="one"/></OMA><OMI>2</OMI></OMA></OMA></OMOBJ>';

    expect(presentOpenMath(xml).meaning).toMatchObject({
      conclusion: "x / (x^2 + 1) = (x + 1)^2",
      formula: "x / (x^2 + 1) = (x + 1)^2"
    });
  });

  it.each([
    [
      "an untrusted PALS content dictionary",
      '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMA><OMS cdbase="https://example.test/cd" cd="pals1" name="compact"/><OMV name="S"/></OMA></OMOBJ>'
    ],
    [
      "a symbol with the wrong arity",
      '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="compact"/><OMV name="S"/><OMV name="T"/></OMA></OMOBJ>'
    ],
    [
      "a malformed binder",
      '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMBIND><OMS cd="quant1" name="forall"/><OMV name="x"/><OMA><OMS cdbase="urn:pals:openmath:cd:v1" cd="pals1" name="compact"/><OMV name="S"/></OMA></OMBIND></OMOBJ>'
    ],
    [
      "an unsupported symbol",
      '<OMOBJ xmlns="http://www.openmath.org/OpenMath"><OMA><OMS cd="relation1" name="lt"/><OMV name="x"/><OMV name="y"/></OMA></OMOBJ>'
    ]
  ])("does not infer meaning from %s", (_label, xml) => {
    const presentation = presentOpenMath(xml);

    expect(presentation.error).toBeNull();
    expect(presentation.nodes.length).toBeGreaterThan(0);
    expect(presentation.meaning).toBeNull();
  });

  it("keeps malformed stored XML visible and reports the parse error", () => {
    const malformed = "<OMOBJ><OMA></OMOBJ>";
    const presentation = presentOpenMath(malformed);

    expect(presentation.error).toBeTruthy();
    expect(presentation.formattedXml).toBe(malformed);
    expect(presentation.nodes).toEqual([]);
    expect(presentation.meaning).toBeNull();
    expect(presentation.truncated).toBe(false);
  });

  it("rejects document types before parsing", () => {
    const xml = '<!DOCTYPE OMOBJ SYSTEM "https://example.test/openmath.dtd"><OMOBJ />';
    const presentation = presentOpenMath(xml);

    expect(presentation.error).toMatch(/DOCTYPE/);
    expect(presentation.formattedXml).toBe(xml);
    expect(presentation.nodes).toEqual([]);
    expect(presentation.meaning).toBeNull();
    expect(presentation.truncated).toBe(false);
  });

  it("bounds the amount of XML rendered by the admin UI", () => {
    const xml = `<OMOBJ>${" ".repeat(256 * 1024)}</OMOBJ>`;
    const presentation = presentOpenMath(xml);

    expect(presentation.error).toMatch(/256 KiB/);
    expect(presentation.nodes).toEqual([]);
    expect(presentation.meaning).toBeNull();
    expect(presentation.truncated).toBe(true);
    expect(new TextEncoder().encode(presentation.formattedXml).byteLength).toBeLessThan(
      256 * 1024 + 8
    );
  });
});
