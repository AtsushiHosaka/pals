export const REQUIRED_DRAFT_COLUMN_TYPES = {
  id: "text",
  canonical_statement: "text",
  openmath_xml: "text",
  proof_strategy: "text",
  sketch_steps: "jsonb",
  embedding: "vector"
} as const;

export const REQUIRED_DRAFT_COLUMNS = Object.freeze(
  Object.keys(REQUIRED_DRAFT_COLUMN_TYPES)
) as readonly (keyof typeof REQUIRED_DRAFT_COLUMN_TYPES)[];

const FILTER_CLAUSE = `
  WHERE (
    $1::text IS NULL
    OR d.id ILIKE '%' || $2::text || '%' ESCAPE E'\\\\'
    OR d.canonical_statement ILIKE '%' || $2::text || '%' ESCAPE E'\\\\'
    OR d.proof_strategy ILIKE '%' || $2::text || '%' ESCAPE E'\\\\'
  )
`;

export const DRAFT_SCHEMA_SQL = `
  SELECT
    attribute.attname AS column_name,
    pg_catalog.format_type(attribute.atttypid, attribute.atttypmod) AS formatted_type,
    table_class.relkind AS relation_kind
  FROM pg_catalog.pg_attribute AS attribute
  JOIN pg_catalog.pg_class AS table_class
    ON table_class.oid = attribute.attrelid
  JOIN pg_catalog.pg_namespace AS table_namespace
    ON table_namespace.oid = table_class.relnamespace
  WHERE table_namespace.nspname = 'public'
    AND table_class.relname = 'dsp_drafts'
    AND attribute.attnum > 0
    AND NOT attribute.attisdropped
`;

export const DRAFT_LIST_SQL = `
  SELECT
    d.id,
    d.canonical_statement
  FROM public.dsp_drafts AS d
  ${FILTER_CLAUSE}
  ORDER BY d.id ASC
  LIMIT $3 OFFSET $4
`;

export const DRAFT_COUNT_SQL = `
  SELECT COUNT(*)::integer AS total
  FROM public.dsp_drafts AS d
  ${FILTER_CLAUSE}
`;

export const DRAFT_DETAIL_SQL = `
  SELECT
    d.id,
    d.canonical_statement,
    d.openmath_xml,
    d.proof_strategy,
    d.sketch_steps
  FROM public.dsp_drafts AS d
  WHERE d.id = $1
  LIMIT 1
`;

export function escapeIlikeLiteral(value: string): string {
  return value.replace(/[\\%_]/g, (character) => `\\${character}`);
}

export function isExpectedDraftColumnType(
  column: keyof typeof REQUIRED_DRAFT_COLUMN_TYPES,
  actual: string
): boolean {
  if (column === "embedding") return /^vector\([1-9]\d*\)$/.test(actual);
  return actual === REQUIRED_DRAFT_COLUMN_TYPES[column];
}
