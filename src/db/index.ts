// Examy — D1 + Drizzle client factory
// Reference: CLAUDE.md Section 7

import { getCloudflareContext } from "@opennextjs/cloudflare";
import { drizzle } from "drizzle-orm/d1";
import * as schema from "./schema";

export async function getDb() {
	const { env } = await getCloudflareContext();
	return drizzle(env.DB, { schema });
}

export * from "./schema";
