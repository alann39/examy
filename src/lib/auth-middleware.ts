// Examy — Simple shared-secret auth middleware
// For bot Python ↔ Workers API communication
// Reference: CLAUDE.md Section 14

import { type NextRequest, NextResponse } from "next/server";
import { getCloudflareContext } from "@opennextjs/cloudflare";

/**
 * Verify the X-Secret header against the WORKERS_KEY environment variable.
 * Used to authenticate requests from the Python bot.
 */
export async function verifyWorkersKey(
	req: NextRequest,
): Promise<{ authorized: boolean; env: CloudflareEnv }> {
	const { env } = await getCloudflareContext();
	const secret = req.headers.get("X-Secret");
	return {
		authorized: secret === env.WORKERS_KEY,
		env,
	};
}

/**
 * Helper to return a 401 Unauthorized response.
 */
export function unauthorizedResponse() {
	return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
}
