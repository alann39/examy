// POST /api/orders/[id]/payment — Create Midtrans Snap transaction
// Reference: CLAUDE.md Section 7, 10

import { NextResponse, type NextRequest } from "next/server";
import { eq } from "drizzle-orm";
import { getCloudflareContext } from "@opennextjs/cloudflare";
import { getDb, orders } from "@/db";
import {
	verifyWorkersKey,
	unauthorizedResponse,
} from "@/lib/auth-middleware";
import { createSnapTransaction } from "@/lib/midtrans";

export async function POST(
	req: NextRequest,
	{ params }: { params: Promise<{ id: string }> },
) {
	try {
		const { authorized } = await verifyWorkersKey(req);
		if (!authorized) return unauthorizedResponse();

		const { id } = await params;
		const db = await getDb();

		// Fetch the order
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

		const order = result[0];

		// Don't create new snap if already exists
		if (order.snapUrl) {
			return NextResponse.json({ snap_url: order.snapUrl });
		}

		// Create Midtrans Snap transaction
		const { env } = await getCloudflareContext();
		const snap = await createSnapTransaction(env.MIDTRANS_SERVER_KEY, {
			orderId: order.orderId,
			amount: order.amount,
			paketType: order.paketType || "basic",
			telegramUser: order.telegramUser,
			chatId: order.chatId,
		});

		// Save snap_url to D1
		await db
			.update(orders)
			.set({ snapUrl: snap.redirect_url })
			.where(eq(orders.orderId, id));

		return NextResponse.json({ snap_url: snap.redirect_url });
	} catch (error) {
		console.error("Error creating payment:", error);
		return NextResponse.json(
			{ error: "Internal server error" },
			{ status: 500 },
		);
	}
}
