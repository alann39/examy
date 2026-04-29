// POST /api/midtrans — Receive Midtrans payment notifications
// Reference: CLAUDE.md Section 7 (Midtrans webhook)
//
// Midtrans sends a POST here when payment status changes.
// We verify SHA-512 signature, update order status, and notify bot.

import { NextResponse, type NextRequest } from "next/server";
import { eq } from "drizzle-orm";
import { getCloudflareContext } from "@opennextjs/cloudflare";
import { getDb, orders } from "@/db";
import {
	verifyMidtransSignature,
	isPaymentSuccess,
} from "@/lib/midtrans";

interface MidtransNotification {
	order_id: string;
	status_code: string;
	gross_amount: string;
	signature_key: string;
	transaction_status: string;
	fraud_status?: string;
	payment_type?: string;
	transaction_id?: string;
}

export async function POST(req: NextRequest) {
	try {
		const data = (await req.json()) as MidtransNotification;
		const { env } = await getCloudflareContext();

		console.log(
			`Midtrans notification: order=${data.order_id} status=${data.transaction_status}`,
		);

		// Step 1: Verify SHA-512 signature
		const isValid = await verifyMidtransSignature(
			{
				order_id: data.order_id,
				status_code: data.status_code,
				gross_amount: data.gross_amount,
				signature_key: data.signature_key,
			},
			env.MIDTRANS_SERVER_KEY,
		);

		if (!isValid) {
			console.error("Invalid Midtrans signature");
			return NextResponse.json(
				{ error: "Invalid signature" },
				{ status: 400 },
			);
		}

		// Step 2: Check if payment is successful
		if (!isPaymentSuccess(data)) {
			// Not a success notification (could be pending, deny, expire, etc.)
			console.log(
				`Non-success status: ${data.transaction_status} for ${data.order_id}`,
			);
			return NextResponse.json({ ok: true });
		}

		// Step 3: Fetch order and check for duplicates
		const db = await getDb();
		const result = await db
			.select()
			.from(orders)
			.where(eq(orders.orderId, data.order_id))
			.limit(1);

		if (result.length === 0) {
			console.error(`Order not found: ${data.order_id}`);
			return NextResponse.json({ error: "Order not found" }, { status: 404 });
		}

		const order = result[0];

		// Prevent double processing
		if (order.status === "processing" || order.status === "completed") {
			console.log(
				`Order ${data.order_id} already ${order.status}, skipping`,
			);
			return NextResponse.json({ ok: true });
		}

		// Step 4: Update status to 'paid'
		await db
			.update(orders)
			.set({ status: "paid" })
			.where(eq(orders.orderId, data.order_id));

		console.log(`Order ${data.order_id} marked as paid`);

		// Step 5: Notify bot Python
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
						type: "processing",
						order_id: data.order_id,
					}),
				});
				console.log(`Bot notified for order ${data.order_id}`);
			} catch (notifyError) {
				// Don't fail the webhook if bot notification fails
				console.error(`Failed to notify bot: ${notifyError}`);
			}
		}

		// Step 6: Trigger n8n Workflow
		if (env.N8N_WEBHOOK_URL && env.N8N_SECRET) {
			try {
				// Generate presigned URL for n8n to download the file (valid for 10 mins)
				const fileUrl = await env.R2_BUCKET.createPresignedUrl(
					"GET",
					order.r2KeyInput as string,
					{ expiresIn: 600 },
				);

				// Generate presigned URL for n8n to upload the generated PDF (valid for 10 mins)
				const r2KeyOutput = `outputs/${order.orderId}/soal.pdf`;
				const uploadUrl = await env.R2_BUCKET.createPresignedUrl(
					"PUT",
					r2KeyOutput,
					{ expiresIn: 600 },
				);

				// Workers public URL for callback
				// We derive it from the current request URL (e.g. https://examy-web.../api/midtrans)
				const urlObj = new URL(req.url);
				const workersUrl = `${urlObj.protocol}//${urlObj.host}`;

				await fetch(env.N8N_WEBHOOK_URL, {
					method: "POST",
					headers: {
						"Content-Type": "application/json",
						"X-Secret": env.N8N_SECRET,
					},
					body: JSON.stringify({
						order_id: order.orderId,
						chat_id: order.chatId,
						paket: order.paketType,
						file_url: fileUrl,
						file_type: order.fileType,
						form_data: order.formData,
						upload_url: uploadUrl,
						r2_key_output: r2KeyOutput,
						callback_url: `${workersUrl}/api/n8n-done`,
					}),
				});
				console.log(`n8n triggered for order ${data.order_id}`);
			} catch (n8nError) {
				console.error(`Failed to trigger n8n: ${n8nError}`);
			}
		}

		return NextResponse.json({ ok: true });
	} catch (error) {
		console.error("Midtrans webhook error:", error);
		return NextResponse.json(
			{ error: "Internal server error" },
			{ status: 500 },
		);
	}
}
