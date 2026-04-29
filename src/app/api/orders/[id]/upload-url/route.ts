// POST /api/orders/[id]/upload-url — Proxy upload file to R2
// Reference: CLAUDE.md Section 8 (Using Opsi A: proxy approach)
//
// Bot Python sends file binary → Workers → R2
// This avoids the need for presigned URLs.

import { NextResponse, type NextRequest } from "next/server";
import { eq } from "drizzle-orm";
import { getCloudflareContext } from "@opennextjs/cloudflare";
import { getDb, orders } from "@/db";
import {
	verifyWorkersKey,
	unauthorizedResponse,
} from "@/lib/auth-middleware";
import { uploadToR2, getContentType } from "@/lib/r2";

export async function POST(
	req: NextRequest,
	{ params }: { params: Promise<{ id: string }> },
) {
	try {
		const { authorized } = await verifyWorkersKey(req);
		if (!authorized) return unauthorizedResponse();

		const { id } = await params;
		const db = await getDb();

		// Fetch the order to get r2_key_input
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

		if (!order.r2KeyInput || !order.fileType) {
			return NextResponse.json(
				{ error: "Order missing file metadata" },
				{ status: 400 },
			);
		}

		// Read the file from request body
		const body = await req.arrayBuffer();

		if (!body || body.byteLength === 0) {
			return NextResponse.json(
				{ error: "No file data in request body" },
				{ status: 400 },
			);
		}

		// Max file size: 20MB
		const MAX_SIZE = 20 * 1024 * 1024;
		if (body.byteLength > MAX_SIZE) {
			return NextResponse.json(
				{ error: "File too large. Maximum size is 20MB." },
				{ status: 413 },
			);
		}

		// Upload to R2
		const { env } = await getCloudflareContext();
		const contentType = getContentType(order.fileType);
		await uploadToR2(env.R2_BUCKET, order.r2KeyInput, body, contentType);

		return NextResponse.json({
			success: true,
			r2_key: order.r2KeyInput,
			size_bytes: body.byteLength,
		});
	} catch (error) {
		console.error("Error uploading file:", error);
		return NextResponse.json(
			{ error: "Internal server error" },
			{ status: 500 },
		);
	}
}
