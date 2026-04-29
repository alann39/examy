// Examy — Minimal home page (API-first, no web UI in Sprint 1)
import { NextResponse } from "next/server";

export default function HomePage() {
	return (
		<main className="flex min-h-screen items-center justify-center bg-gray-50">
			<div className="text-center">
				<h1 className="text-4xl font-bold text-gray-900 mb-2">Examy</h1>
				<p className="text-gray-600">
					Platform Pembuat Soal Otomatis via Telegram
				</p>
				<p className="text-sm text-gray-400 mt-4">API is running ✅</p>
			</div>
		</main>
	);
}
