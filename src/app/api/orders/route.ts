// POST /api/orders — Create a new order
// Reference: CLAUDE.md Section 7

import { NextResponse, type NextRequest } from "next/server";
import { getDb, orders } from "@/db";
import {
	verifyWorkersKey,
	unauthorizedResponse,
} from "@/lib/auth-middleware";

interface CreateOrderBody {
	chat_id: string | number;
	paket: string;
	form_data?: Record<string, unknown>;
	file_type: string;
	telegram_username?: string;
}

export async function POST(req: NextRequest) {
	try {
		// Auth check
		const { authorized } = await verifyWorkersKey(req);
		if (!authorized) return unauthorizedResponse();

		// Parse request body
		const body = (await req.json()) as CreateOrderBody;
		const { chat_id, paket, form_data, file_type, telegram_username } = body;

		// Validate required fields
		if (!chat_id || !paket || !file_type) {
			return NextResponse.json(
				{ error: "Missing required fields: chat_id, paket, file_type" },
				{ status: 400 },
			);
		}

		// Validate paket type
		if (!["basic", "pro"].includes(paket)) {
			return NextResponse.json(
				{ error: 'Invalid paket type. Must be "basic" or "pro"' },
				{ status: 400 },
			);
		}

		// Validate file type
		if (!["pdf", "docx"].includes(file_type)) {
			return NextResponse.json(
				{ error: 'Invalid file type. Must be "pdf" or "docx"' },
				{ status: 400 },
			);
		}

		// Generate order ID: EXM-{8 random chars}
		const orderId = `EXM-${crypto.randomUUID().slice(0, 8).toUpperCase()}`;
		const r2Key = `inputs/${orderId}/materi.${file_type}`;
		const amount = paket === "pro" ? 10000 : 5000;

		// Insert into D1
		const db = await getDb();
		await db.insert(orders).values({
			orderId,
			chatId: String(chat_id),
			telegramUser: telegram_username || null,
			paketType: paket as "basic" | "pro",
			formData: form_data || null,
			fileType: file_type as "pdf" | "docx",
			r2KeyInput: r2Key,
			amount,
		});

		return NextResponse.json({
			order_id: orderId,
			r2_key: r2Key,
			amount,
		});
	} catch (error) {
		console.error("Error creating order:", error);
		return NextResponse.json(
			{ error: "Internal server error" },
			{ status: 500 },
		);
	}
}
