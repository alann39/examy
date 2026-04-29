// Examy — R2 Storage helpers (proxy approach)
// Reference: CLAUDE.md Section 8
//
// Workers R2 bindings don't support native presigned URLs.
// Instead, we proxy upload/download through Workers endpoints.

export async function uploadToR2(
	bucket: R2Bucket,
	key: string,
	body: ReadableStream | ArrayBuffer | ArrayBufferView,
	contentType: string,
): Promise<R2Object> {
	const result = await bucket.put(key, body, {
		httpMetadata: { contentType },
	});
	if (!result) {
		throw new Error(`Failed to upload to R2: ${key}`);
	}
	return result;
}

export async function getFromR2(
	bucket: R2Bucket,
	key: string,
): Promise<R2ObjectBody | null> {
	return bucket.get(key);
}

export async function deleteFromR2(
	bucket: R2Bucket,
	key: string,
): Promise<void> {
	await bucket.delete(key);
}

/**
 * Get the content type for a given file extension.
 */
export function getContentType(fileType: string): string {
	switch (fileType) {
		case "pdf":
			return "application/pdf";
		case "docx":
			return "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
		default:
			return "application/octet-stream";
	}
}
