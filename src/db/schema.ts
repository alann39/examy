// Examy Database Schema — Cloudflare D1 + Drizzle ORM
// Reference: CLAUDE.md Section 6

import { sqliteTable, text, integer, index } from "drizzle-orm/sqlite-core";

export const orders = sqliteTable(
	"orders",
	{
		id: text("id")
			.primaryKey()
			.$defaultFn(() => crypto.randomUUID()),
		orderId: text("order_id").unique().notNull(), // Format: EXM-{RANDOM8}
		chatId: text("chat_id").notNull(), // Telegram chat_id
		telegramUser: text("telegram_username"),
		paketType: text("paket_type", { enum: ["basic", "pro"] }),
		status: text("status", {
			enum: ["pending", "paid", "processing", "completed", "failed"],
		}).default("pending"),
		fileType: text("file_type", { enum: ["pdf", "docx"] }),
		r2KeyInput: text("r2_key_input"), // inputs/{orderId}/materi.pdf
		r2KeyOutput: text("r2_key_output"), // outputs/{orderId}/soal.pdf
		formData: text("form_data", { mode: "json" }), // JSON data soal dari form
		filloutUrl: text("fillout_url"),
		snapUrl: text("snap_url"), // URL Midtrans Snap
		amount: integer("amount").notNull(),
		createdAt: integer("created_at", { mode: "timestamp" }).$defaultFn(
			() => new Date(),
		),
		completedAt: integer("completed_at", { mode: "timestamp" }),
	},
	(t) => ({
		chatIdx: index("chat_id_idx").on(t.chatId),
	}),
);

export const userSessions = sqliteTable("user_sessions", {
	chatId: text("chat_id").primaryKey(),
	state: text("state"),
	tempData: text("temp_data", { mode: "json" }).$defaultFn(() => ({})),
	updatedAt: integer("updated_at", { mode: "timestamp" }).$defaultFn(
		() => new Date(),
	),
});
