import { createCorrelationId, toDatabaseIssue } from "@/lib/db/errors";
import { checkDraftReadiness } from "@/lib/db/readiness";

export const dynamic = "force-dynamic";

export async function GET(): Promise<Response> {
  const correlationId = createCorrelationId();

  try {
    const checks = await checkDraftReadiness(correlationId);
    return Response.json(
      { status: "ready", checks },
      { headers: responseHeaders() }
    );
  } catch (error) {
    const issue = toDatabaseIssue(error);
    return Response.json(
      {
        status: "not_ready",
        error: {
          kind: issue.kind,
          correlation_id: issue.correlation_id
        }
      },
      {
        headers: responseHeaders(),
        status: 503
      }
    );
  }
}

function responseHeaders(): HeadersInit {
  return {
    "cache-control": "no-store"
  };
}
