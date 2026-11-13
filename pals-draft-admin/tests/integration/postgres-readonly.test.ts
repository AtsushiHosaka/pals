import type { PoolClient } from "pg";
import { Pool } from "pg";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));

import {
  assertDraftCatalogReady
} from "@/lib/db/readiness";
import { DRAFT_SCHEMA_SQL } from "@/lib/drafts/queries";

const adminDatabaseUrl = process.env.PALS_TEST_ADMIN_DATABASE_URL?.trim();
const readerDatabaseUrl = process.env.PALS_TEST_DATABASE_URL?.trim();
const describePostgres =
  adminDatabaseUrl && readerDatabaseUrl ? describe : describe.skip;

describePostgres("PostgreSQL Draft reader integration", () => {
  let adminPool: Pool;
  let readerPool: Pool;

  beforeAll(async () => {
    adminPool = new Pool({ connectionString: adminDatabaseUrl });
    readerPool = new Pool({
      application_name: "pals-draft-admin-integration",
      connectionString: readerDatabaseUrl
    });
  }, 30_000);

  afterAll(async () => {
    await readerPool?.end();
    await adminPool?.end();
  });

  it("converges attributes, memberships, and default privileges", async () => {
    const roleResult = await adminPool.query<{
      rolbypassrls: boolean;
      rolcanlogin: boolean;
      rolconfig: string[] | null;
      rolcreatedb: boolean;
      rolcreaterole: boolean;
      rolinherit: boolean;
      rolreplication: boolean;
      rolsuper: boolean;
    }>(`
      SELECT
        rolbypassrls,
        rolcanlogin,
        rolconfig,
        rolcreatedb,
        rolcreaterole,
        rolinherit,
        rolreplication,
        rolsuper
      FROM pg_catalog.pg_roles
      WHERE rolname = 'pals_draft_reader'
    `);

    expect(roleResult.rows[0]).toMatchObject({
      rolbypassrls: false,
      rolcanlogin: true,
      rolcreatedb: false,
      rolcreaterole: false,
      rolinherit: false,
      rolreplication: false,
      rolsuper: false
    });
    expect(roleResult.rows[0]?.rolconfig).toContain(
      "default_transaction_read_only=on"
    );

    const membershipResult = await adminPool.query<{ total: number }>(`
      SELECT COUNT(*)::integer AS total
      FROM pg_catalog.pg_auth_members AS membership
      JOIN pg_catalog.pg_roles AS reader
        ON reader.rolname = 'pals_draft_reader'
      WHERE membership.roleid = reader.oid OR membership.member = reader.oid
    `);
    expect(membershipResult.rows[0]?.total).toBe(0);

    const defaultAclResult = await adminPool.query<{ total: number }>(`
      SELECT COUNT(*)::integer AS total
      FROM pg_catalog.pg_default_acl AS defaults
      CROSS JOIN LATERAL pg_catalog.aclexplode(defaults.defaclacl) AS privilege
      JOIN pg_catalog.pg_roles AS reader
        ON reader.oid = privilege.grantee
      WHERE reader.rolname = 'pals_draft_reader'
    `);
    expect(defaultAclResult.rows[0]?.total).toBe(0);
  });

  it("allows only required Draft columns and rejects writes or migration reads", async () => {
    const privilegeResult = await adminPool.query<{
      canonical_statement_select: boolean;
      connect_database: boolean;
      create_schema: boolean;
      embedding_select: boolean;
      execute_readiness: boolean;
      id_select: boolean;
      insert_view: boolean;
      openmath_xml_select: boolean;
      physical_catalog_select: boolean;
      proof_strategy_select: boolean;
      schema_usage: boolean;
      sketch_steps_select: boolean;
      table_select: boolean;
      truncate_view: boolean;
      update_view: boolean;
      delete_view: boolean;
    }>(`
      SELECT
        has_database_privilege(
          'pals_draft_reader',
          current_database(),
          'CONNECT'
        ) AS connect_database,
        has_schema_privilege(
          'pals_draft_reader',
          'public',
          'USAGE'
        ) AS schema_usage,
        has_schema_privilege(
          'pals_draft_reader',
          'public',
          'CREATE'
        ) AS create_schema,
        has_table_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'SELECT'
        ) AS table_select,
        has_table_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'INSERT'
        ) AS insert_view,
        has_table_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'UPDATE'
        ) AS update_view,
        has_table_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'DELETE'
        ) AS delete_view,
        has_table_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'TRUNCATE'
        ) AS truncate_view,
        has_column_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'id',
          'SELECT'
        ) AS id_select,
        has_column_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'canonical_statement',
          'SELECT'
        ) AS canonical_statement_select,
        has_column_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'openmath_xml',
          'SELECT'
        ) AS openmath_xml_select,
        has_column_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'proof_strategy',
          'SELECT'
        ) AS proof_strategy_select,
        has_column_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'sketch_steps',
          'SELECT'
        ) AS sketch_steps_select,
        has_column_privilege(
          'pals_draft_reader',
          'public.dsp_drafts',
          'embedding',
          'SELECT'
        ) AS embedding_select,
        has_column_privilege(
          'pals_draft_reader',
          'public.pfi_catalog_generations',
          'generation_id',
          'SELECT'
        ) AS physical_catalog_select,
        has_function_privilege(
          'pals_draft_reader',
          'public.pals_draft_catalog_has_schema_version(text)',
          'EXECUTE'
        ) AS execute_readiness
    `);
    expect(privilegeResult.rows[0]).toEqual({
      canonical_statement_select: true,
      connect_database: true,
      create_schema: false,
      embedding_select: false,
      execute_readiness: true,
      id_select: true,
      insert_view: false,
      openmath_xml_select: true,
      physical_catalog_select: false,
      proof_strategy_select: true,
      schema_usage: true,
      sketch_steps_select: true,
      table_select: false,
      truncate_view: false,
      update_view: false,
      delete_view: false
    });

    const reader = await readerPool.connect();
    const deniedMutation = expect.stringMatching(/^(42501|25006|42809|55000)$/);
    try {
      await expect(reader.query("SELECT COUNT(*) FROM public.dsp_drafts")).resolves.toBeTruthy();
      const readOnly = await reader.query<{ transaction_read_only: string }>(
        "SHOW transaction_read_only"
      );
      expect(readOnly.rows[0]?.transaction_read_only).toBe("on");

      await expect(
        reader.query("UPDATE public.dsp_drafts SET proof_strategy = proof_strategy")
      ).rejects.toMatchObject({ code: deniedMutation });
      await expect(
        reader.query("INSERT INTO public.dsp_drafts (id) VALUES ('forbidden')")
      ).rejects.toMatchObject({ code: deniedMutation });
      await expect(
        reader.query("DELETE FROM public.dsp_drafts")
      ).rejects.toMatchObject({ code: deniedMutation });
      await expect(
        reader.query("TRUNCATE public.dsp_drafts")
      ).rejects.toMatchObject({ code: deniedMutation });
      await expect(
        reader.query("CREATE TABLE public.pfi_forbidden (id text)")
      ).rejects.toMatchObject({ code: expect.stringMatching(/^(42501|25006)$/) });
      await expect(
        reader.query("UPDATE public.pfi_catalog_active SET singleton = singleton")
      ).rejects.toMatchObject({ code: expect.stringMatching(/^(42501|25006)$/) });
      await expect(
        reader.query("SET ROLE pals_api_schema_owner")
      ).rejects.toMatchObject({ code: "42501" });
      await expect(
        reader.query("GRANT SELECT ON public.dsp_drafts TO pals_draft_reader")
      ).rejects.toMatchObject({ code: expect.stringMatching(/^(42501|25006)$/) });
      await expect(
        reader.query(
          "SELECT generation_id FROM public.pfi_catalog_generations"
        )
      ).rejects.toMatchObject({ code: "42501" });
    } finally {
      reader.release();
    }
  });

  it("passes the constrained API-owned view schema and readiness function", async () => {
    const reader = await readerPool.connect();
    try {
      const schema = await reader.query<{
        column_name: string;
        relation_kind: string;
      }>(DRAFT_SCHEMA_SQL);
      expect(schema.rows).toHaveLength(6);
      expect(schema.rows.every((column) => column.relation_kind === "v")).toBe(true);

      await expect(
        assertDraftCatalogReady(reader as PoolClient)
      ).resolves.toEqual({ database: true, schema: true });
    } finally {
      reader.release();
    }
  });
});
