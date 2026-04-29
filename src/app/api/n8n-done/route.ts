// POST /api/n8n-done — Receive callback from n8n after AI generation is complete
// Reference: CLAUDE.md Section 7

import { NextResponse, type NextRequest } from "next/server";
import { eq } from "drizzle-orm";
import { getCloudflareContext } from "@opennextjs/cloudflare";
import { getDb, orders } from "@/db";

interface N8nCallback {
	order_id: string;
	r2_key_output: string;
	fillout_url?: string;
}

export async function POST(req: NextRequest) {
	try {
		const { env } = await getCloudflareContext();

		// Authenticate n8n request using X-Secret header
		const secret = req.headers.get("X-Secret");
		if (secret !== env.N8N_SECRET) {
			return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
		}

		const data = (await req.json()) as N8nCallback;
		if (!data.order_id || !data.r2_key_output) {
			return NextResponse.json(
				{ error: "Missing order_id or r2_key_output" },
				{ status: 400 },
			);
		}

		console.log(`n8n callback received for order ${data.order_id}`);

		const db = await getDb();

		// Fetch the order
		const result = await db
			.select()
			.from(orders)
			.where(eq(orders.orderId, data.order_id))
			.limit(1);

		if (result.length === 0) {
			return NextResponse.json({ error: "Order not found" }, { status: 404 });
		}

		const order = result[0];

		// Generate presigned URL for downloading the PDF (valid for 30 mins)
		const pdfUrl = await env.R2_BUCKET.createPresignedUrl(
			"GET",
			data.r2_key_output,
			{ expiresIn: 1800 },
		);

		// Update order in D1
		await db
			.update(orders)
			.set({
				status: "completed",
				r2KeyOutput: data.r2_key_output,
				filloutUrl: data.fillout_url || null,
				completedAt: new Date(),
			})
			.where(eq(orders.orderId, data.order_id));

		// Delete input file from R2
		if (order.r2KeyInput) {
			try {
				await env.R2_BUCKET.delete(order.r2KeyInput);
			} catch (e) {
				console.error(`Failed to delete input file ${order.r2KeyInput}: ${e}`);
			}
		}

		// Notify Python Bot
		if (env.BOT_INTERNAL_URL) {
			try {
				await fetch(`${env.BOT_INTERNAL_URL}/notify`, {
					method: "POST",
					headers: {
						"Content-Type": "application/json",
						"X-Secret": env.BOT_SECRET || "",
					},
					body: JSON.stringify({
						chat_id: order.chatId,
						type: "done",
						order_id: data.order_id,
						pdf_url: pdfUrl,
						fillout_url: data.fillout_url,
					}),
				});
			} catch (e) {
				console.error(`Failed to notify bot of completion: ${e}`);
			}
		}

		return NextResponse.json({ ok: true });
	} catch (error) {
		console.error("Error in n8n callback:", error);
		return NextResponse.json(
			{ error: "Internal server error" },
			{ status: 500 },
		);
	}
}
