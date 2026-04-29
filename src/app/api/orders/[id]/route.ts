// GET /api/orders/[id] — Get order by orderId
// Reference: CLAUDE.md Section 7

import { NextResponse, type NextRequest } from "next/server";
import { eq } from "drizzle-orm";
import { getDb, orders } from "@/db";
import {
	verifyWorkersKey,
	unauthorizedResponse,
} from "@/lib/auth-middleware";

export async function GET(
	req: NextRequest,
	{ params }: { params: Promise<{ id: string }> },
) {
	try {
		const { authorized } = await verifyWorkersKey(req);
		if (!authorized) return unauthorizedResponse();

		const { id } = await params;
		const db = await getDb();

		const result = await db
			.select()
			.from(orders)
			.where(eq(orders.orderId, id))
			.limit(1);

		if (result.length === 0) {
			return NextResponse.json(
				{ error: "Order not found" },
				{ status: 404 },
			);
		}

		return NextResponse.json(result[0]);
	} catch (error) {
		console.error("Error fetching order:", error);
		return NextResponse.json(
			{ error: "Internal server error" },
			{ status: 500 },
		);
	}
}
