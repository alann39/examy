CREATE TABLE `orders` (
	`id` text PRIMARY KEY NOT NULL,
	`order_id` text NOT NULL,
	`chat_id` text NOT NULL,
	`telegram_username` text,
	`paket_type` text,
	`status` text DEFAULT 'pending',
	`file_type` text,
	`r2_key_input` text,
	`r2_key_output` text,
	`form_data` text,
	`fillout_url` text,
	`snap_url` text,
	`amount` integer NOT NULL,
	`created_at` integer,
	`completed_at` integer
);
--> statement-breakpoint
CREATE UNIQUE INDEX `orders_order_id_unique` ON `orders` (`order_id`);--> statement-breakpoint
CREATE INDEX `chat_id_idx` ON `orders` (`chat_id`);--> statement-breakpoint
CREATE TABLE `user_sessions` (
	`chat_id` text PRIMARY KEY NOT NULL,
	`state` text,
	`temp_data` text,
	`updated_at` integer
);
