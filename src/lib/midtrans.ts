// Examy — Midtrans Snap Integration (raw REST API)
// Reference: CLAUDE.md Section 10
//
// Uses direct REST API calls instead of midtrans-client SDK
// because the SDK is not compatible with Cloudflare Workers edge runtime.

const SNAP_SANDBOX_URL = "https://app.sandbox.midtrans.com/snap/v1/transactions";
const SNAP_PRODUCTION_URL = "https://app.midtrans.com/snap/v1/transactions";

interface SnapTransactionParams {
	orderId: string;
	amount: number;
	paketType: string;
	telegramUser: string | null;
	chatId: string;
}

interface SnapResponse {
	token: string;
	redirect_url: string;
}

/**
 * Create a Midtrans Snap transaction via REST API.
 * Returns the redirect_url for the payment page.
 */
export async function createSnapTransaction(
	serverKey: string,
	params: SnapTransactionParams,
	isProduction = false,
): Promise<SnapResponse> {
	const url = isProduction ? SNAP_PRODUCTION_URL : SNAP_SANDBOX_URL;

	// Basic Auth: ServerKey + ":" → Base64
	const authString = btoa(`${serverKey}:`);

	const payload = {
		transaction_details: {
			order_id: params.orderId,
			gross_amount: params.amount,
		},
		item_details: [
			{
				id: "soal-001",
				price: params.amount,
				quantity: 1,
				name: `Examy ${params.paketType === "pro" ? "Pro" : "Basic"} - ${params.orderId}`,
			},
		],
		customer_details: {
			first_name: params.telegramUser ?? `User ${params.chatId}`,
			email: `user_${params.chatId}@examy.id`,
		},
		expiry: {
			unit: "hour",
			duration: 1,
		},
	};

	const response = await fetch(url, {
		method: "POST",
		headers: {
			"Content-Type": "application/json",
			Accept: "application/json",
			Authorization: `Basic ${authString}`,
		},
		body: JSON.stringify(payload),
	});

	if (!response.ok) {
		const error = await response.text();
		throw new Error(`Midtrans Snap API error: ${response.status} - ${error}`);
	}

	return (await response.json()) as SnapResponse;
}

/**
 * Verify Midtrans notification signature using SHA-512.
 * Formula: SHA512(order_id + status_code + gross_amount + server_key)
 *
 * Uses Web Crypto API (compatible with Workers edge runtime).
 */
export async function verifyMidtransSignature(
	data: {
		order_id: string;
		status_code: string;
		gross_amount: string;
		signature_key: string;
	},
	serverKey: string,
): Promise<boolean> {
	const raw = `${data.order_id}${data.status_code}${data.gross_amount}${serverKey}`;

	// SHA-512 via Web Crypto API
	const encoder = new TextEncoder();
	const hashBuffer = await crypto.subtle.digest(
		"SHA-512",
		encoder.encode(raw),
	);

	// Convert ArrayBuffer to hex string
	const hashArray = Array.from(new Uint8Array(hashBuffer));
	const hashHex = hashArray.map((b) => b.toString(16).padStart(2, "0")).join("");

	return hashHex === data.signature_key;
}

/**
 * Check if a Midtrans transaction status indicates successful payment.
 */
export function isPaymentSuccess(data: {
	transaction_status: string;
	fraud_status?: string;
}): boolean {
	return (
		(data.transaction_status === "capture" &&
			data.fraud_status === "accept") ||
		data.transaction_status === "settlement"
	);
}
