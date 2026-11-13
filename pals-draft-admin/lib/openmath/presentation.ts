import { XMLBuilder, XMLParser, XMLValidator } from "fast-xml-parser";

const ATTRIBUTE_KEY = ":@";
const ATTRIBUTE_PREFIX = "@_";
const MAX_XML_BYTES = 256 * 1024;
const MAX_TREE_DEPTH = 64;
const MAX_TREE_NODES = 2_000;
const OPENMATH_CDBASE = "http://www.openmath.org/cd";
const PALS_CDBASE = "urn:pals:openmath:cd:v1";

interface SymbolSpec {
  arity: number | null;
  minimumArity?: number;
  role: "application" | "binder" | "constant";
}

const SYMBOL_SPECS: Record<string, SymbolSpec> = {
  "alg1:one": { arity: 0, role: "constant" },
  "alg1:zero": { arity: 0, role: "constant" },
  "arith1:abs": { arity: 1, role: "application" },
  "arith1:divide": { arity: 2, role: "application" },
  "arith1:minus": { arity: 2, role: "application" },
  "arith1:plus": { arity: null, minimumArity: 2, role: "application" },
  "arith1:power": { arity: 2, role: "application" },
  "arith1:times": { arity: null, minimumArity: 2, role: "application" },
  "arith1:unary_minus": { arity: 1, role: "application" },
  "fns1:lambda": { arity: null, role: "binder" },
  "logic1:and": { arity: null, minimumArity: 2, role: "application" },
  "logic1:implies": { arity: 2, role: "application" },
  "pals1:compact": { arity: 1, role: "application" },
  "pals1:continuous_on": { arity: 2, role: "application" },
  "pals1:dimension": { arity: 1, role: "application" },
  "pals1:domain": { arity: 1, role: "application" },
  "pals1:finite_dimensional": { arity: 1, role: "application" },
  "pals1:linear_map": { arity: 1, role: "application" },
  "pals1:nullity": { arity: 1, role: "application" },
  "pals1:rank": { arity: 1, role: "application" },
  "quant1:forall": { arity: null, role: "binder" },
  "relation1:eq": { arity: 2, role: "application" },
  "set1:in": { arity: 2, role: "application" },
  "set1:map": { arity: 2, role: "application" },
  "set1:set": { arity: null, minimumArity: 1, role: "application" },
  "set1:setdiff": { arity: 2, role: "application" },
  "set1:subset": { arity: 2, role: "application" },
  "setname1:N": { arity: 0, role: "constant" },
  "setname1:R": { arity: 0, role: "constant" }
};

const PROPOSITION_SYMBOLS = new Set([
  "logic1:and",
  "logic1:implies",
  "pals1:compact",
  "pals1:continuous_on",
  "pals1:finite_dimensional",
  "pals1:linear_map",
  "relation1:eq",
  "set1:in",
  "set1:subset"
]);

const parser = new XMLParser({
  attributeNamePrefix: ATTRIBUTE_PREFIX,
  ignoreAttributes: false,
  parseTagValue: false,
  preserveOrder: true,
  processEntities: false,
  trimValues: false
});

const builder = new XMLBuilder({
  attributeNamePrefix: ATTRIBUTE_PREFIX,
  format: true,
  ignoreAttributes: false,
  indentBy: "  ",
  preserveOrder: true,
  processEntities: false,
  suppressEmptyNode: true
});

export interface OpenMathNode {
  children: OpenMathNode[];
  detail?: string;
  label: string;
  tag: string;
  type: string;
}

export interface OpenMathMeaning {
  assumptions: string[];
  conclusion: string;
  formula: string;
  quantifier: string | null;
  typeContext: OpenMathTypeBinding[];
}

export interface OpenMathTypeBinding {
  expression: string;
  type: string;
}

export interface OpenMathPresentation {
  error: string | null;
  formattedXml: string;
  meaning: OpenMathMeaning | null;
  nodes: OpenMathNode[];
  truncated: boolean;
}

export function presentOpenMath(xml: string): OpenMathPresentation {
  try {
    if (new TextEncoder().encode(xml).byteLength > MAX_XML_BYTES) {
      throw new Error("The XML document exceeds the 256 KiB display limit.");
    }
    if (xml.toUpperCase().includes("<!DOCTYPE")) {
      throw new Error("DOCTYPE declarations are not supported.");
    }
    const validation = XMLValidator.validate(xml);
    if (validation !== true) {
      throw new Error(validation.err.msg);
    }
    const parsed = parser.parse(xml) as unknown;
    if (!Array.isArray(parsed) || parsed.length === 0) {
      throw new Error("The XML document has no root element.");
    }
    const budget = { nodes: 0 };
    const nodes = parsed.flatMap((value) => toOpenMathNode(value, 0, budget));
    if (nodes.length === 0) {
      throw new Error("The XML document has no OpenMath elements.");
    }
    return {
      error: null,
      formattedXml: builder.build(parsed).trim(),
      meaning: buildMeaning(nodes[0]),
      nodes,
      truncated: false
    };
  } catch (error) {
    const preview = boundedPreview(xml);
    return {
      error: error instanceof Error ? error.message : "Unknown XML parsing error.",
      formattedXml: preview.value,
      meaning: null,
      nodes: [],
      truncated: preview.truncated
    };
  }
}

function buildMeaning(root: OpenMathNode | undefined): OpenMathMeaning | null {
  if (!root) return null;
  if (!isSupportedSemanticNode(root) || !isProposition(root)) return null;
  const original = root.tag === "OMOBJ" ? root.children[0] : root;
  if (!original) return null;

  let expression = original;
  let quantifier: string | null = null;
  if (isBinding(expression, "quant1:forall") || isBinding(expression, "quant1:exists")) {
    const variables = expression.children[1]?.children.map((node) => node.label) ?? [];
    const prefix = expression.children[0]?.label === "quant1:exists" ? "There exist" : "For all";
    quantifier = variables.length > 0 ? `${prefix} ${joinWords(variables)}` : null;
    expression = expression.children[2] ?? expression;
  }

  const implication = applicationArguments(expression, "logic1:implies");
  const assumptions = implication
    ? flattenConjunction(implication[0]).map(renderPhrase)
    : [];
  const conclusion = renderPhrase(implication?.[1] ?? expression);

  return {
    assumptions,
    conclusion,
    formula: renderExpression(original),
    quantifier,
    typeContext: inferTypeContext(original)
  };
}

function inferTypeContext(root: OpenMathNode): OpenMathTypeBinding[] {
  const compactImage = findApplications(root, "pals1:continuous_on").find(
    ([domain, map]) =>
      domain?.tag === "OMV" &&
      map?.tag === "OMV" &&
      findApplications(root, "pals1:compact").some(
        ([candidate]) => candidate?.tag === "OMV" && candidate.label === domain.label
      ) &&
      findApplications(root, "pals1:compact").some(([candidate]) => {
        const image = applicationArguments(candidate, "set1:map");
        return (
          image?.[0]?.tag === "OMV" &&
          image[0].label === map.label &&
          image[1]?.tag === "OMV" &&
          image[1].label === domain.label
        );
      })
  );
  if (compactImage?.[0] && compactImage[1]) {
    return [
      { expression: compactImage[0].label, type: "Set α" },
      { expression: compactImage[1].label, type: "α → β" },
      { expression: "α, β (implicit)", type: "types equipped with topologies" }
    ];
  }

  const linearMap = findApplications(root, "pals1:linear_map").find(
    ([candidate]) => candidate?.tag === "OMV"
  )?.[0];
  if (linearMap) {
    const finiteDomain = findApplications(root, "pals1:finite_dimensional").some(
      ([candidate]) => {
        const domain = applicationArguments(candidate, "pals1:domain");
        return domain?.[0]?.tag === "OMV" && domain[0].label === linearMap.label;
      }
    );
    return [
      { expression: linearMap.label, type: "linear map" },
      ...(finiteDomain
        ? [{ expression: `domain(${linearMap.label})`, type: "finite-dimensional space" }]
        : [])
    ];
  }

  const inferred = new Map<string, string>();
  for (const [value, set] of findApplications(root, "set1:in")) {
    if (value?.tag !== "OMV" || set?.tag !== "OMS") continue;
    if (set.label === "setname1:R") inferred.set(value.label, "ℝ");
    if (set.label === "setname1:N") inferred.set(value.label, "ℕ");
  }

  for (const [domain, map] of findApplications(root, "pals1:continuous_on")) {
    if (!isRealDomain(domain)) continue;
    if (map?.tag === "OMV" && hasRealRangeConstraint(root, map.label)) {
      inferred.set(`${map.label}|ℝ`, "ℝ → ℝ");
    }
    if (map?.tag === "OMBIND" && map.children[0]?.label === "fns1:lambda") {
      for (const variable of map.children[1]?.children ?? []) {
        if (variable.tag === "OMV") inferred.set(variable.label, "ℝ");
      }
    }
  }

  const variables = orderedVariables(root);
  if (new Set(variables).size !== variables.length) return [];
  return variables.flatMap((name) => {
    const directType = inferred.get(name);
    if (directType) return [{ expression: name, type: directType }];
    const restrictedType = inferred.get(`${name}|ℝ`);
    return restrictedType ? [{ expression: `${name}|ℝ`, type: restrictedType }] : [];
  });
}

function findApplications(root: OpenMathNode, symbol: string): OpenMathNode[][] {
  const matches: OpenMathNode[][] = [];
  const visit = (node: OpenMathNode) => {
    const args = applicationArguments(node, symbol);
    if (args) matches.push(args);
    node.children.forEach(visit);
  };
  visit(root);
  return matches;
}

function hasRealRangeConstraint(root: OpenMathNode, mapName: string): boolean {
  return findApplications(root, "set1:subset").some(([image, codomain]) => {
    const mapped = applicationArguments(image, "set1:map");
    return (
      mapped?.[0]?.tag === "OMV" &&
      mapped[0].label === mapName &&
      isRealDomain(mapped[1]) &&
      codomain?.tag === "OMS" &&
      codomain.label === "setname1:R"
    );
  });
}

function isRealDomain(node: OpenMathNode | undefined): boolean {
  if (node?.tag === "OMS" && node.label === "setname1:R") return true;
  return applicationArguments(node, "set1:setdiff")?.[0]?.label === "setname1:R";
}

function orderedVariables(root: OpenMathNode): string[] {
  const variables: string[] = [];
  const visit = (node: OpenMathNode) => {
    if (node.tag === "OMBIND") {
      for (const variable of node.children[1]?.children ?? []) {
        if (variable.tag === "OMV") variables.push(variable.label);
      }
    }
    node.children.forEach(visit);
  };
  visit(root);
  return variables;
}

function isSupportedSemanticNode(node: OpenMathNode): boolean {
  switch (node.tag) {
    case "OMOBJ":
      return node.children.length === 1 && node.children.every(isSupportedSemanticNode);
    case "OMV":
      return Boolean(node.label) && node.label !== "Unnamed variable";
    case "OMI":
      return /^-?\d+$/.test(node.label);
    case "OMS":
      return supportedSymbol(node) !== null;
    case "OMBVAR":
      return node.children.length > 0 && node.children.every((child) => child.tag === "OMV");
    case "OMBIND": {
      if (node.children.length !== 3 || node.children[1]?.tag !== "OMBVAR") return false;
      const binder = supportedSymbol(node.children[0]);
      return (
        Boolean(binder && SYMBOL_SPECS[binder]?.role === "binder") &&
        node.children.every(isSupportedSemanticNode)
      );
    }
    case "OMA": {
      if (node.children.length < 2) return false;
      const [operator, ...args] = node.children;
      if (!operator) return false;
      if (operator.tag === "OMV") {
        return args.length === 1 && node.children.every(isSupportedSemanticNode);
      }
      const symbol = supportedSymbol(operator);
      const spec = symbol ? SYMBOL_SPECS[symbol] : undefined;
      if (!spec || spec.role !== "application") return false;
      if (spec.arity !== null && args.length !== spec.arity) return false;
      if (spec.minimumArity && args.length < spec.minimumArity) return false;
      return node.children.every(isSupportedSemanticNode);
    }
    default:
      return false;
  }
}

function isProposition(node: OpenMathNode): boolean {
  const expression = node.tag === "OMOBJ" ? node.children[0] : node;
  if (!expression) return false;
  if (expression.tag === "OMBIND") {
    return (
      supportedSymbol(expression.children[0]) === "quant1:forall" &&
      Boolean(expression.children[2] && isProposition(expression.children[2]))
    );
  }
  if (expression.tag !== "OMA") return false;
  const symbol = supportedSymbol(expression.children[0]);
  if (!symbol || !PROPOSITION_SYMBOLS.has(symbol)) return false;
  if (symbol === "logic1:and" || symbol === "logic1:implies") {
    return expression.children.slice(1).every(isProposition);
  }
  return true;
}

function supportedSymbol(node: OpenMathNode | undefined): string | null {
  if (node?.tag !== "OMS" || !SYMBOL_SPECS[node.label]) return null;
  const [cd] = node.label.split(":", 1);
  const expectedBase = cd === "pals1" ? PALS_CDBASE : OPENMATH_CDBASE;
  if (node.detail && node.detail !== expectedBase) return null;
  if (cd === "pals1" && node.detail !== PALS_CDBASE) return null;
  return node.label;
}

function renderPhrase(node: OpenMathNode | undefined): string {
  if (!node) return "Unknown expression";
  const continuous = applicationArguments(node, "pals1:continuous_on");
  if (continuous?.length === 2) {
    return `${renderExpression(continuous[1])} is continuous on ${renderExpression(continuous[0])}`;
  }
  const compact = applicationArguments(node, "pals1:compact");
  if (compact?.length === 1) {
    return `${renderExpression(compact[0])} is compact`;
  }
  const linearMap = applicationArguments(node, "pals1:linear_map");
  if (linearMap?.length === 1) {
    return `${renderExpression(linearMap[0])} is a linear map`;
  }
  const finiteDimensional = applicationArguments(node, "pals1:finite_dimensional");
  if (finiteDimensional?.length === 1) {
    return `${renderExpression(finiteDimensional[0])} is finite-dimensional`;
  }
  const membership = applicationArguments(node, "set1:in");
  if (membership?.length === 2) {
    return `${renderExpression(membership[0])} belongs to ${renderExpression(membership[1])}`;
  }
  const subset = applicationArguments(node, "set1:subset");
  if (subset?.length === 2) {
    return `${renderExpression(subset[0])} is a subset of ${renderExpression(subset[1])}`;
  }
  const negation = applicationArguments(node, "logic1:not");
  if (negation?.length === 1) {
    return `It is not true that ${renderPhrase(negation[0]).toLowerCase()}`;
  }
  return renderExpression(node);
}

const PRECEDENCE = {
  binding: 0,
  implication: 1,
  conjunction: 2,
  relation: 3,
  setDifference: 4,
  addition: 5,
  multiplication: 6,
  unary: 7,
  power: 8,
  application: 9,
  atom: 10
} as const;

interface RenderedExpression {
  precedence: number;
  text: string;
}

function renderExpression(node: OpenMathNode | undefined): string {
  return renderExpressionNode(node).text;
}

function renderExpressionNode(node: OpenMathNode | undefined): RenderedExpression {
  if (!node) return atom("?");
  if (node.tag === "OMOBJ") return renderExpressionNode(node.children[0]);
  if (node.tag === "OMV" || node.tag === "OMI" || node.tag === "OMSTR") {
    return atom(node.label);
  }
  if (node.tag === "OMS") {
    return atom(renderSymbol(node.label));
  }
  if (node.tag === "OMBIND") {
    const binder = node.children[0]?.label;
    const variables = node.children[1]?.children.map((child) => child.label) ?? [];
    const body = renderExpression(node.children[2]);
    if (binder === "fns1:lambda") {
      return rendered(`${variables.join(", ")} ↦ ${body}`, PRECEDENCE.binding);
    }
    if (binder === "quant1:forall") {
      return rendered(`∀ ${variables.join(", ")}, ${body}`, PRECEDENCE.binding);
    }
    return rendered(`${renderExpression(node.children[0])} ${variables.join(", ")}. ${body}`, PRECEDENCE.binding);
  }
  if (node.tag !== "OMA" || node.children.length === 0) {
    return atom(node.label);
  }

  const operator = node.children[0];
  const args = node.children.slice(1).map(renderExpressionNode);
  switch (operator?.label) {
    case "logic1:implies":
      return infix(args, " ⟹ ", PRECEDENCE.implication, { wrapLeftEqual: true });
    case "logic1:and":
      return infix(args, " ∧ ", PRECEDENCE.conjunction);
    case "relation1:eq":
      return infix(args, " = ", PRECEDENCE.relation, { wrapEqual: true });
    case "arith1:plus":
      return infix(args, " + ", PRECEDENCE.addition);
    case "arith1:minus":
      return infix(args, " − ", PRECEDENCE.addition, { wrapRightEqual: true });
    case "arith1:times":
      return infix(args, " · ", PRECEDENCE.multiplication);
    case "arith1:divide":
      return infix(args, " / ", PRECEDENCE.multiplication, { wrapRightEqual: true });
    case "arith1:power": {
      const base = childText(args[0], PRECEDENCE.power, true);
      const exponent = childText(args[1], PRECEDENCE.power);
      return rendered(`${base}^${exponent}`, PRECEDENCE.power);
    }
    case "arith1:abs":
      return rendered(`|${args[0]?.text ?? "?"}|`, PRECEDENCE.application);
    case "arith1:unary_minus":
      return rendered(`−${childText(args[0], PRECEDENCE.unary)}`, PRECEDENCE.unary);
    case "set1:in":
      return infix(args, " ∈ ", PRECEDENCE.relation, { wrapEqual: true });
    case "set1:subset":
      return infix(args, " ⊆ ", PRECEDENCE.relation, { wrapEqual: true });
    case "set1:set":
      return atom(`{${args.map((argument) => argument.text).join(", ")}}`);
    case "set1:setdiff":
      return infix(args, " \\ ", PRECEDENCE.setDifference, { wrapRightEqual: true });
    case "set1:map":
      return application(args[0]?.text ?? "?", args.slice(1));
    case "pals1:continuous_on":
      return application("ContinuousOn", args);
    case "pals1:compact":
      return application("Compact", args);
    case "pals1:rank":
      return application("rank", args);
    case "pals1:nullity":
      return application("nullity", args);
    case "pals1:dimension":
      return application("dim", args);
    case "pals1:domain":
      return application("domain", args);
    case "pals1:linear_map":
      return application("LinearMap", args);
    case "pals1:finite_dimensional":
      return application("FiniteDimensional", args);
    default:
      return application(renderExpression(operator), args);
  }
}

function application(name: string, args: RenderedExpression[]): RenderedExpression {
  return rendered(`${name}(${args.map((argument) => argument.text).join(", ")})`, PRECEDENCE.application);
}

function atom(text: string): RenderedExpression {
  return rendered(text, PRECEDENCE.atom);
}

function childText(
  child: RenderedExpression | undefined,
  parentPrecedence: number,
  wrapEqual = false
): string {
  if (!child) return "?";
  return child.precedence < parentPrecedence || (wrapEqual && child.precedence === parentPrecedence)
    ? `(${child.text})`
    : child.text;
}

function infix(
  args: RenderedExpression[],
  separator: string,
  precedence: number,
  options: { wrapEqual?: boolean; wrapLeftEqual?: boolean; wrapRightEqual?: boolean } = {}
): RenderedExpression {
  const text = args
    .map((argument, index) =>
      childText(
        argument,
        precedence,
        Boolean(
          options.wrapEqual ||
          (index === 0 && options.wrapLeftEqual) ||
          (index > 0 && options.wrapRightEqual)
        )
      )
    )
    .join(separator);
  return rendered(text, precedence);
}

function rendered(text: string, precedence: number): RenderedExpression {
  return { precedence, text };
}

function flattenConjunction(node: OpenMathNode | undefined): OpenMathNode[] {
  const conjunction = applicationArguments(node, "logic1:and");
  return conjunction ? conjunction.flatMap(flattenConjunction) : node ? [node] : [];
}

function applicationArguments(
  node: OpenMathNode | undefined,
  symbol: string
): OpenMathNode[] | null {
  if (node?.tag !== "OMA" || node.children[0]?.label !== symbol) return null;
  return node.children.slice(1);
}

function isBinding(node: OpenMathNode, symbol: string): boolean {
  return node.tag === "OMBIND" && node.children[0]?.label === symbol;
}

function renderSymbol(symbol: string): string {
  const constants: Record<string, string> = {
    "alg1:one": "1",
    "alg1:zero": "0",
    "logic1:false": "false",
    "logic1:true": "true",
    "set1:emptyset": "∅",
    "setname1:C": "ℂ",
    "setname1:N": "ℕ",
    "setname1:P": "ℙ",
    "setname1:Q": "ℚ",
    "setname1:R": "ℝ",
    "setname1:Z": "ℤ"
  };
  return constants[symbol] ?? symbol;
}

function joinWords(values: string[]): string {
  if (values.length < 2) return values[0] ?? "";
  return `${values.slice(0, -1).join(", ")} and ${values.at(-1)}`;
}

function boundedPreview(xml: string): { truncated: boolean; value: string } {
  const encoded = new TextEncoder().encode(xml);
  if (encoded.byteLength <= MAX_XML_BYTES) {
    return { truncated: false, value: xml };
  }
  const value = new TextDecoder().decode(encoded.slice(0, MAX_XML_BYTES));
  return { truncated: true, value: `${value}\n…` };
}

function toOpenMathNode(
  value: unknown,
  depth: number,
  budget: { nodes: number }
): OpenMathNode[] {
  if (!isRecord(value)) {
    return [];
  }
  const tag = Object.keys(value).find((key) => key !== ATTRIBUTE_KEY && key !== "#text");
  if (!tag) {
    return [];
  }
  if (depth > MAX_TREE_DEPTH) {
    throw new Error(`The XML tree exceeds the ${MAX_TREE_DEPTH}-level display limit.`);
  }
  budget.nodes += 1;
  if (budget.nodes > MAX_TREE_NODES) {
    throw new Error(`The XML tree exceeds the ${MAX_TREE_NODES}-node display limit.`);
  }
  const attributes = readAttributes(value[ATTRIBUTE_KEY]);
  const content = Array.isArray(value[tag]) ? value[tag] : [];
  const text = content
    .filter((item): item is Record<string, unknown> => isRecord(item) && "#text" in item)
    .map((item) => String(item["#text"]))
    .join("")
    .trim();

  return [
    {
      children: content.flatMap((child) => toOpenMathNode(child, depth + 1, budget)),
      ...describeNode(tag, attributes, text),
      tag
    }
  ];
}

function readAttributes(value: unknown): Record<string, string> {
  if (!isRecord(value)) {
    return {};
  }
  return Object.fromEntries(
    Object.entries(value).map(([key, attribute]) => [
      key.startsWith(ATTRIBUTE_PREFIX) ? key.slice(ATTRIBUTE_PREFIX.length) : key,
      String(attribute)
    ])
  );
}

function describeNode(
  tag: string,
  attributes: Record<string, string>,
  text: string
): Pick<OpenMathNode, "detail" | "label" | "type"> {
  switch (tag) {
    case "OMOBJ":
      return { detail: attributes.version ? `OpenMath ${attributes.version}` : undefined, label: "Object", type: "Root" };
    case "OMA":
      return { label: "Application", type: "Expression" };
    case "OMBIND":
      return { label: "Binding", type: "Expression" };
    case "OMBVAR":
      return { label: "Bound variables", type: "Binder" };
    case "OMS":
      return {
        detail: attributes.cdbase,
        label: [attributes.cd, attributes.name].filter(Boolean).join(":") || "Unnamed symbol",
        type: "Symbol"
      };
    case "OMV":
      return { label: attributes.name || "Unnamed variable", type: "Variable" };
    case "OMI":
      return { label: text || "0", type: "Integer" };
    case "OMSTR":
      return { label: text, type: "String" };
    default:
      return { label: tag, type: "OpenMath node" };
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
