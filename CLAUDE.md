# CLAUDE.md — Examy: Platform Pembuat Soal Otomatis via Telegram

> Panduan produksi untuk **Antigravity IDE + n8n**.
> Baca seluruh dokumen sebelum memulai development.

---

## 1. RINGKASAN PRODUK

**Produk:** Examy
**Tagline:** Buat soal ujian dari materi PDF/Word langsung dari Telegram.
**Target user:** Guru, dosen, instruktur kursus.
**Model bisnis:** Pay-per-run — bayar per eksekusi, tidak ada langganan.
**Interface utama:** Telegram Bot — input & output 100% lewat Telegram.
**Backend:** Next.js 15 di Cloudflare Workers (API routes, webhook, database, storage).

### Paket Layanan

| Paket | Output | Harga |
|-------|--------|-------|
| **Basic** | PDF soal | Rp 5.000 / run |
| **Pro** | PDF soal + Form online (Fillout) | Rp 10.000 / run |

---

## 2. ARSITEKTUR HYBRID (KEPUTUSAN FINAL)

```
┌─────────────────────────────────────────────────────────────────┐
│                    TELEGRAM BOT (Python)                        │
│                    Hosting: Render.com                          │
│                                                                 │
│  Guru upload PDF/DOCX → isi form data soal → pilih paket       │
│  → bot kirim tombol [💳 Bayar via Midtrans]                     │
│  → user tap → browser → bayar → kembali ke Telegram            │
└──────────┬──────────────────────────────────┬───────────────────┘
           │ semua HTTP ke Workers API         │ kirim PDF hasil
           ▼                                   │
┌──────────────────────────────────────────────┘
│           CLOUDFLARE WORKERS                                    │
│           (Next.js 15 via OpenNext)                             │
│           Hosting: Cloudflare — gratis, NO SLEEP                │
│                                                                 │
│  /api/telegram   ← Telegram webhook (opsional, lihat Sec. 16)  │
│  /api/midtrans   ← Midtrans payment notification               │
│  /api/n8n-done   ← n8n callback setelah soal selesai           │
│  /api/orders     ← CRUD order dari bot Python                  │
│                                                                 │
│  Cloudflare D1   ← Database (SQLite at edge)                   │
│  Cloudflare R2   ← File storage (materi + output PDF)          │
└─────────────────────────────┬───────────────────────────────────┘
                              │ trigger webhook
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    n8n WORKFLOW                                  │
│                    Hosting: Render.com (service terpisah)       │
│                                                                 │
│  Download R2 → Ekstrak teks → Claude API → Build PDF           │
│  → Upload R2 → [Fillout API*] → callback ke /api/n8n-done      │
│                                (* Paket Pro saja)               │
└─────────────────────────────────────────────────────────────────┘
```

### Pembagian Tanggung Jawab

| Komponen | Tugas | Hosting |
|----------|-------|---------|
| Python Bot | Percakapan Telegram, terima file, tombol bayar, kirim hasil | Render.com |
| Cloudflare Workers | Webhook Midtrans, CRUD D1, upload/download R2, trigger n8n | Cloudflare (gratis) |
| n8n | Orkestrasi: ekstrak → AI → PDF → Fillout | Render.com (service terpisah) |

> **Kenapa Python bot tetap di Render?**
> `python-telegram-bot` butuh proses yang berjalan terus.
> Cloudflare Workers serverless — hanya aktif saat ada HTTP request.
> Solusinya: Workers handle semua HTTP dan data, bot Python fokus ke logika Telegram.

---

## 3. TECH STACK FINAL

| Komponen | Tool | Keterangan |
|----------|------|------------|
| Bot interface | `python-telegram-bot` | Framework bot Python |
| Bot hosting | Render.com | Free tier + UptimeRobot |
| Backend / API | Next.js 15 App Router | API Routes + Server Actions |
| Backend runtime | Cloudflare Workers (OpenNext) | Serverless, no sleep, 100K req/hari gratis |
| Database | **Cloudflare D1** | SQLite at edge, gantikan Supabase |
| ORM | **Drizzle ORM** | Type-safe queries untuk D1 |
| Storage | **Cloudflare R2** | Gratis s/d 10GB, egress $0 |
| Auth | Better Auth | Siap pakai untuk dashboard (roadmap v2) |
| Payment | **Midtrans Snap** | Link redirect, semua metode bayar |
| Workflow engine | n8n | Orkestrasi AI + build PDF |
| AI generator | Claude API (claude-sonnet-4-6) | Generate soal dari teks |
| Form online | Fillout API | Paket Pro |
| CI/CD | GitHub Actions | Auto-deploy ke Cloudflare |
| Base template | `ifindev/fullstack-next-cloudflare` | Fondasi Next.js + Cloudflare |

---

## 4. STRUKTUR PROYEK

```
examy/
├── apps/
│   ├── web/                              ← Next.js 15 (Cloudflare Workers)
│   │   ├── src/
│   │   │   ├── app/
│   │   │   │   └── api/
│   │   │   │       ├── telegram/
│   │   │   │       │   └── route.ts      Terima update Telegram (opsional)
│   │   │   │       ├── midtrans/
│   │   │   │       │   └── route.ts      Terima notif pembayaran Midtrans
│   │   │   │       ├── n8n-done/
│   │   │   │       │   └── route.ts      Terima callback n8n selesai
│   │   │   │       └── orders/
│   │   │   │           ├── route.ts      POST create order
│   │   │   │           └── [id]/
│   │   │   │               ├── route.ts          GET order by id
│   │   │   │               ├── upload-url/route.ts  GET presigned URL upload
│   │   │   │               └── payment/route.ts     POST create Snap URL
│   │   │   ├── lib/
│   │   │   │   ├── db.ts                 D1 + Drizzle client
│   │   │   │   ├── r2.ts                 Upload / presigned URL / delete R2
│   │   │   │   └── midtrans.ts           Create Snap + verifikasi signature
│   │   │   └── drizzle/
│   │   │       └── schema.ts             Skema tabel D1
│   │   ├── wrangler.jsonc
│   │   └── package.json
│   │
│   └── bot/                              ← Python Telegram Bot (Render.com)
│       ├── bot.py                        Entry point
│       ├── config.py                     Env vars
│       ├── handlers/
│       │   ├── start.py                  /start, main menu
│       │   ├── conversation.py           ConversationHandler (alur utama)
│       │   └── payment.py                Tombol bayar, konfirmasi
│       ├── services/
│       │   ├── workers_api.py            HTTP client ke Cloudflare Workers
│       │   └── form_parser.py            Parse teks form → dict terstruktur
│       ├── requirements.txt
│       └── render.yaml
│
├── .github/
│   └── workflows/
│       └── deploy.yml                    Auto-deploy web ke Cloudflare
└── README.md
```

---

## 5. ALUR LENGKAP (END-TO-END)

```
STEP 1 — Upload & Form
──────────────────────────────────────────────────────────
Guru: /start
Bot:  [📄 Buat Soal]  [❓ Bantuan]

Guru: [📄 Buat Soal]
Bot:  Kirim file materi kamu (PDF atau Word .docx, maks 20MB)

Guru: [Upload materi_fisika.pdf]
      ← Bot upload ke R2 via Workers API (create_order + upload_url)
Bot:  ✅ File diterima! Isi detail soal berikut:

      Mata Pelajaran: ___
      Jenjang: ___ (SD/SMP/SMA/Kuliah)
      Jenis Soal: ___ (Pilihan Ganda / Essay / Campuran)
      Jumlah Soal: ___
      Kesulitan: ___ (Mudah / Sedang / Sulit)
      Topik: ___ (opsional)
      Kunci Jawaban: ___ (Ya / Tidak)

Guru: Mata Pelajaran: Fisika
      Jenjang: SMA
      Jenis Soal: Pilihan Ganda
      Jumlah Soal: 30
      Kesulitan: Sedang
      Kunci Jawaban: Ya

STEP 2 — Pilih Paket
──────────────────────────────────────────────────────────
Bot:  Pilih paket output:

      📄 Basic   — PDF soal          Rp 5.000
      📄+🌐 Pro  — PDF + Form Online  Rp 10.000... [Pilih Basic]  [Pilih Pro]

STEP 3 — Invoice & Bayar
──────────────────────────────────────────────────────────
Guru: [Pilih Pro]
Bot:  📋 RINGKASAN ORDER
      ─────────────────────────────
      Order    : EXM-A1B2C3
      Produk   : Pro — 30 Soal PG Fisika SMA
      Total    : Rp 10.000
      ─────────────────────────────
      [✅ Lanjut Bayar]  [❌ Batal]

Guru: [✅ Lanjut Bayar]
      ← Bot panggil Workers /api/orders/{id}/payment → dapat snap_url

Bot:  Klik tombol berikut untuk membayar:
      [💳 Bayar Rp 10.000 via Midtrans →]
      Tersedia: Transfer Bank, QRIS, GoPay, OVO, ShopeePay, dll.
      Link aktif 1 jam.

--- Guru tap → browser → pilih metode → bayar ---

STEP 4 — Notifikasi & Proses
──────────────────────────────────────────────────────────
Midtrans → POST /api/midtrans (Workers)
Workers  → verifikasi SHA-512 → update D1 → trigger n8n
Workers  → HTTP ke bot Python → bot kirim notif ke guru

Bot:  ✅ Pembayaran berhasil!
      Soal kamu sedang dibuat... ⏳ (1–3 menit)

--- n8n: download R2 → ekstrak teks → Claude → build PDF → upload R2 ---

n8n → POST /api/n8n-done (Workers)
Workers → update D1 → generate presigned URL → HTTP ke bot Python

STEP 5 — Hasil Dikirim
──────────────────────────────────────────────────────────
Bot:  🎉 Soal siap!
      [⬇️ Unduh PDF — 30 Soal PG Fisika SMA]
      [🌐 Buka Form Online Fillout →]    ← khusus Paket Pro
      ⚠️ Link aktif 30 menit.
```

---

## 6. DATABASE SCHEMA (Cloudflare D1 + Drizzle)

```typescript
// apps/web/src/drizzle/schema.ts
import { sqliteTable, text, integer, index } from 'drizzle-orm/sqlite-core'

export const orders = sqliteTable('orders', {
  id:           text('id').primaryKey().$defaultFn(() => crypto.randomUUID()),
  orderId:      text('order_id').unique().notNull(),    // Format: EXM-{RANDOM8}
  chatId:       text('chat_id').notNull(),              // Telegram chat_id
  telegramUser: text('telegram_username'),
  paketType:    text('paket_type', { enum: ['basic', 'pro'] }),
  status:       text('status', {
                  enum: ['pending','paid','processing','completed','failed']
                }).default('pending'),
  fileType:     text('file_type', { enum: ['pdf', 'docx'] }),
  r2KeyInput:   text('r2_key_input'),                   // inputs/{orderId}/materi.pdf
  r2KeyOutput:  text('r2_key_output'),                  // outputs/{orderId}/soal.pdf
  formData:     text('form_data', { mode: 'json' }),    // JSON data soal dari form
  filloutUrl:   text('fillout_url'),
  snapUrl:      text('snap_url'),                       // URL Midtrans Snap
  amount:       integer('amount').notNull(),
  createdAt:    integer('created_at', { mode: 'timestamp' }).$defaultFn(() => new Date()),
  completedAt:  integer('completed_at', { mode: 'timestamp' }),
}, (t) => ({
  chatIdx: index('chat_id_idx').on(t.chatId),
}))

export const userSessions = sqliteTable('user_sessions', {
  chatId:    text('chat_id').primaryKey(),
  state:     text('state'),
  tempData:  text('temp_data', { mode: 'json' }).$defaultFn(() => ({})),
  updatedAt: integer('updated_at', { mode: 'timestamp' }).$defaultFn(() => new Date()),
})
```

---

## 7. CLOUDFLARE WORKERS — API ROUTES

### `/api/orders` — Create order + upload URL

```typescript
// POST: buat order baru, return presigned URL untuk upload file
export async function POST(req: NextRequest) {
  const { env } = getRequestContext()
  const { chat_id, paket, form_data, file_type } = await req.json()

  const orderId = `EXM-${crypto.randomUUID().slice(0,8).toUpperCase()}`
  const r2Key   = `inputs/${orderId}/materi.${file_type}`

  const db = drizzle(env.DB)
  await db.insert(orders).values({
    orderId, chatId: chat_id, paketType: paket,
    formData: form_data, fileType: file_type, r2KeyInput: r2Key,
    amount: paket === 'pro' ? 10000 : 5000
  })

  // Presigned URL upload ke R2 (aktif 15 menit)
  const uploadUrl = await env.R2_BUCKET.createPresignedUrl('PUT', r2Key, { expiresIn: 900 })
  return NextResponse.json({ order_id: orderId, upload_url: uploadUrl })
}
```

### `/api/orders/[id]/payment` — Buat Midtrans Snap

```typescript
export async function POST(req: NextRequest, { params }) {
  const { env } = getRequestContext()
  const order = await getOrder(env, params.id)

  const snapUrl = await createSnapTransaction(env, order)

  await updateOrder(env, params.id, { snapUrl })
  return NextResponse.json({ snap_url: snapUrl })
}
```

### `/api/midtrans` — Terima notifikasi Midtrans

```typescript
export async function POST(req: NextRequest) {
  const { env } = getRequestContext()
  const data = await req.json()

  if (!verifyMidtransSignature(data, env.MIDTRANS_SERVER_KEY)) {
    return NextResponse.json({ error: 'Invalid signature' }, { status: 400 })
  }

  const isSuccess =
    (data.transaction_status === 'capture' && data.fraud_status === 'accept') ||
    data.transaction_status === 'settlement'

  if (!isSuccess) return NextResponse.json({ ok: true })

  const order = await getOrder(env, data.order_id)
  if (order.status === 'processing') return NextResponse.json({ ok: true }) // cegah double

  await updateOrder(env, data.order_id, { status: 'paid' })
  await triggerN8n(env, order)

  // Notif bot Python agar kirim pesan "sedang diproses" ke guru
  await notifyBot(env, order.chatId, { type: 'processing' })

  return NextResponse.json({ ok: true })
}
```

### `/api/n8n-done` — Callback setelah n8n selesai

```typescript
export async function POST(req: NextRequest) {
  const { env } = getRequestContext()

  if (req.headers.get('X-Secret') !== env.N8N_SECRET) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
  }

  const { order_id, r2_key_output, fillout_url } = await req.json()

  const pdfUrl = await env.R2_BUCKET.createPresignedUrl('GET', r2_key_output, { expiresIn: 1800 })

  await updateOrder(env, order_id, {
    status: 'completed', r2KeyOutput: r2_key_output,
    filloutUrl: fillout_url, completedAt: new Date()
  })

  const order = await getOrder(env, order_id)

  // Hapus file input dari R2
  await env.R2_BUCKET.delete(order.r2KeyInput)

  // Notif bot Python untuk kirim PDF ke guru
  await notifyBot(env, order.chatId, { type: 'done', pdf_url: pdfUrl, fillout_url })

  return NextResponse.json({ ok: true })
}
```

---

## 8. CLOUDFLARE R2 — STORAGE

```typescript
// apps/web/src/lib/r2.ts
// R2 diakses via Workers binding — tidak perlu boto3/AWS SDK

export async function getUploadUrl(env: CloudflareEnv, key: string) {
  return env.R2_BUCKET.createPresignedUrl('PUT', key, { expiresIn: 900 })   // 15 menit
}

export async function getDownloadUrl(env: CloudflareEnv, key: string) {
  return env.R2_BUCKET.createPresignedUrl('GET', key, { expiresIn: 1800 })  // 30 menit
}

export async function deleteFile(env: CloudflareEnv, key: string) {
  return env.R2_BUCKET.delete(key)
}
```

### Struktur Bucket

```
examy-files/
├── inputs/
│   └── {orderId}/materi.pdf     ← Hapus setelah n8n selesai (/api/n8n-done)
└── outputs/
    └── {orderId}/soal.pdf       ← Hapus setelah 24 jam (Cloudflare Cron Trigger)
```

### wrangler.jsonc

```jsonc
{
  "name": "examy-web",
  "main": ".open-next/worker.js",
  "compatibility_date": "2025-03-01",
  "compatibility_flags": ["nodejs_compat"],
  "d1_databases": [{
    "binding": "DB",
    "database_name": "examy-db",
    "database_id": "YOUR_D1_ID",
    "migrations_dir": "./src/drizzle"
  }],
  "r2_buckets": [{
    "binding": "R2_BUCKET",
    "bucket_name": "examy-files",
    "preview_bucket_name": "examy-files-dev"
  }],
  "triggers": {
    "crons": ["0 2 * * *"]   // Cleanup R2 output setiap hari jam 02.00
  }
}
```

---

## 9. BOT PYTHON — SERVICE LAYER KE WORKERS

Bot Python tidak punya database atau storage sendiri. Semua operasi data lewat HTTP ke Workers.

```python
# apps/bot/services/workers_api.py
import requests, os

WORKERS_URL = os.getenv('WORKERS_URL')
WORKERS_KEY = os.getenv('WORKERS_KEY')

def _h():
    return {'X-Secret': WORKERS_KEY, 'Content-Type': 'application/json'}

def create_order(chat_id: int, paket: str, form_data: dict, file_type: str) -> dict:
    """Buat order di D1, return order_id + upload_url untuk R2."""
    res = requests.post(f'{WORKERS_URL}/api/orders', json={
        'chat_id': str(chat_id), 'paket': paket,
        'form_data': form_data, 'file_type': file_type
    }, headers=_h(), timeout=10)
    return res.json()   # { order_id, upload_url }

def upload_file_to_r2(upload_url: str, file_bytes: bytes, file_type: str):
    """Upload file langsung ke R2 via presigned URL (PUT request)."""
    content_type = 'application/pdf' if file_type == 'pdf' else \
                   'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    requests.put(upload_url, data=file_bytes,
                 headers={'Content-Type': content_type}, timeout=30)

def get_snap_url(order_id: str) -> str:
    """Buat transaksi Midtrans Snap, return redirect URL."""
    res = requests.post(f'{WORKERS_URL}/api/orders/{order_id}/payment',
                        headers=_h(), timeout=10)
    return res.json()['snap_url']

def get_order(order_id: str) -> dict:
    """Ambil data order dari D1."""
    res = requests.get(f'{WORKERS_URL}/api/orders/{order_id}', headers=_h(), timeout=10)
    return res.json()
```

### Endpoint di Bot Python (untuk di-hit Workers)

```python
# apps/bot/bot.py — Flask minimal, hanya untuk:
# 1. Health check (UptimeRobot)
# 2. Terima notif dari Workers (payment sukses + n8n selesai)

@app.route('/health')
def health():
    return {'status': 'ok'}

@app.route('/notify', methods=['POST'])
def notify():
    """Workers memanggil ini untuk notif bot agar kirim pesan ke guru."""
    data = request.get_json()
    if request.headers.get('X-Secret') != os.getenv('BOT_SECRET'):
        return {'error': 'unauthorized'}, 401

    chat_id    = data['chat_id']
    notif_type = data['type']

    if notif_type == 'processing':
        asyncio.run(send_processing_message(chat_id))
    elif notif_type == 'done':
        asyncio.run(send_result(chat_id, data['pdf_url'], data.get('fillout_url')))

    return {'ok': True}
```

---

## 10. MIDTRANS SNAP

```typescript
// apps/web/src/lib/midtrans.ts
import { createHash } from 'crypto'
import midtransClient from 'midtrans-client'

export function getSnapClient(serverKey: string) {
  return new midtransClient.Snap({ isProduction: true, serverKey })
}

export async function createSnapTransaction(env: CloudflareEnv, order: Order) {
  const snap = getSnapClient(env.MIDTRANS_SERVER_KEY)
  const tx   = await snap.createTransaction({
    transaction_details: { order_id: order.orderId, gross_amount: order.amount },
    item_details: [{
      id: 'soal-001', price: order.amount, quantity: 1,
      name: `Examy ${order.paketType === 'pro' ? 'Pro' : 'Basic'} - ${order.orderId}`
    }],
    customer_details: {
      first_name: order.telegramUser ?? `User ${order.chatId}`,
      email: `user_${order.chatId}@examy.id`
    },
    expiry: { unit: 'hour', duration: 1 }
  })
  return tx.redirect_url
}

export function verifyMidtransSignature(data: any, serverKey: string): boolean {
  const raw = `${data.order_id}${data.status_code}${data.gross_amount}${serverKey}`
  const sig  = createHash('sha512').update(raw).digest('hex')
  return sig === data.signature_key
}
```

---

## 11. n8n WORKFLOW

### Trigger dari Workers

```typescript
async function triggerN8n(env: CloudflareEnv, order: Order) {
  const fileUrl = await env.R2_BUCKET.createPresignedUrl(
    'GET', order.r2KeyInput!, { expiresIn: 600 }   // 10 menit
  )
  await fetch(env.N8N_WEBHOOK_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Secret': env.N8N_SECRET },
    body: JSON.stringify({
      order_id:     order.orderId,
      chat_id:      order.chatId,
      paket:        order.paketType,
      file_url:     fileUrl,
      file_type:    order.fileType,
      form_data:    order.formData,
      callback_url: `${env.WORKERS_URL}/api/n8n-done`
    })
  })
}
```

### Node Map n8n

```
[Webhook: Terima dari Workers]
         │
         ▼
[HTTP: Download file dari R2 presigned URL]
         │
         ▼
[IF: file_type = pdf atau docx]
    │                    │
  PDF                  DOCX
    │                    │
[Extract PDF Text]  [Extract DOCX Text]
    │                    │
    └────────┬───────────┘
             ▼
[HTTP: Claude API (claude-sonnet-4-6)]
  System Prompt : lihat Section 12
  User Message  : {form_data} + "\n\n[MATERI]:\n" + {teks}
             │
             ▼
[Code: Parse JSON soal + validasi struktur]   ← referensi: Section 22.1
             │
             ▼
[Code: Build HTML template soal (rapi, siap cetak)]   ← referensi: Section 22.2
             │
             ▼
[HTTP: HTML-to-PDF → dapat bytes PDF]
             │
             ▼
[HTTP: Upload PDF ke R2]
  key = outputs/{order_id}/soal.pdf
             │
             ▼
[IF: paket = "pro"]
    │             │
   YES            NO
    │             └──→ [HTTP: POST {callback_url} tanpa fillout_url] → STOP
    ▼
[HTTP: Fillout API → Create form dari JSON soal]
             │
             ▼
[HTTP: POST {callback_url}]
  body: { order_id, r2_key_output, fillout_url }
```

---

## 12. SYSTEM PROMPT AI

```
Kamu adalah asisten profesional pembuat soal ujian untuk guru Indonesia.
Tugasmu: analisis materi yang diberikan dan buat soal sesuai instruksi.

ATURAN:
1. Output HANYA JSON valid — tanpa teks lain, tanpa backtick markdown.
2. Soal harus bersumber dari materi yang diberikan, bukan pengetahuan umum.
3. Bahasa Indonesia formal dan jelas.
4. Jumlah soal, tipe, dan kesulitan harus persis sesuai instruksi.

FORMAT OUTPUT:
{
  "meta": {
    "mata_pelajaran": "string",
    "jenjang": "string",
    "jumlah_soal": number,
    "tipe": "pilihan_ganda | essay | campuran",
    "kesulitan": "string"
  },
  "soal": [
    {
      "nomor": number,
      "tipe": "pilihan_ganda | essay | benar_salah",
      "pertanyaan": "string",
      "pilihan": { "A": "...", "B": "...", "C": "...", "D": "...", "E": "..." },
      "jawaban": "string",
      "penjelasan": "string"
    }
  ]
}

Field "pilihan" diisi null untuk soal essay dan benar_salah.
```

### User Message (dirakit otomatis)

```
Buat soal dengan ketentuan:
- Mata Pelajaran : {mata_pelajaran}
- Jenjang        : {jenjang}
- Jenis Soal     : {jenis_soal}
- Jumlah Soal    : {jumlah_soal}
- Kesulitan      : {kesulitan}
- Topik          : {topik}
- Kunci Jawaban  : {kunci_jawaban}

[MATERI]:
{teks_hasil_ekstraksi}
```

---

## 13. ESTIMASI BIAYA OPERASIONAL PER RUN

| Komponen | Basic | Pro |
|----------|-------|-----|
| Claude Sonnet API (~3K token) | ~Rp 200 | ~Rp 200 |
| Cloudflare Workers + D1 + R2 | Rp 0 | Rp 0 |
| Fillout API | — | ~Rp 50 |
| Midtrans fee (~1.5% + Rp 2.000 flat) | ~Rp 2.075 | ~Rp 2.150 |
| **Total COGS** | **~Rp 2.275** | **~Rp 2.400** |
| **Harga jual** | **Rp 5.000** | **Rp 10.000** |
| **Margin** | **~54%** | **~76%** |

### Hosting per bulan

| Service | Biaya |
|---------|-------|
| Cloudflare Workers + D1 + R2 | **$0** |
| Render.com bot Python | **$0** free tier |
| Render.com n8n | **$0** free tier |
| UptimeRobot | **$0** |
| **Total hosting** | **$0 / bulan** |

---

## 14. VARIABEL ENVIRONMENT

### Cloudflare Workers (set via `wrangler secret put`)

```bash
wrangler secret put MIDTRANS_SERVER_KEY     # Mid-server-XXXXX
wrangler secret put N8N_WEBHOOK_URL         # https://examy-n8n.onrender.com/webhook/examy
wrangler secret put N8N_SECRET              # random_string_panjang
wrangler secret put FILLOUT_API_KEY         # fill_...
wrangler secret put TELEGRAM_TOKEN          # bot:XXXXX
wrangler secret put WORKERS_KEY             # shared key dengan bot Python
wrangler secret put BOT_INTERNAL_URL        # https://examy-bot.onrender.com
wrangler secret put WORKERS_URL             # https://examy-web.username.workers.dev
wrangler secret put ADMIN_TELEGRAM_ID       # 123456789
```

### Bot Python (`.env` di Render)

```env
TELEGRAM_TOKEN=bot:XXXXX
WORKERS_URL=https://examy-web.username.workers.dev
WORKERS_KEY=shared_key_sama_dengan_atas
BOT_SECRET=secret_untuk_notif_dari_workers
PRICE_BASIC=5000
PRICE_PRO=10000
ADMIN_TELEGRAM_ID=123456789
PORT=10000
```

---

## 15. STATE MACHINE BOT

```
States (ConversationHandler python-telegram-bot):
  IDLE
  WAITING_FILE          Menunggu upload PDF/DOCX
  WAITING_FORM          Menunggu isi form data soal
  WAITING_PAKET         Menunggu pilih Basic / Pro
  WAITING_PAYMENT       Invoice ditampilkan
  PROCESSING            n8n sedang jalan (locked)

Transitions:
  IDLE            → WAITING_FILE     /buat atau 📄 Buat Soal
  WAITING_FILE    → WAITING_FORM     File valid → create_order() + upload ke R2
  WAITING_FORM    → WAITING_PAKET    Form lengkap → simpan ke temp_data session
  WAITING_PAKET   → WAITING_PAYMENT  Paket dipilih → get_snap_url() → kirim tombol
  WAITING_PAYMENT → PROCESSING       Workers terima Midtrans OK → notif bot
  PROCESSING      → IDLE             Workers terima n8n-done → bot kirim PDF
```

---

## 16. SETUP RENDER.COM

### Dua Web Service

```
Render Dashboard:
├── examy-bot   (Web Service Python — apps/bot/)
└── examy-n8n   (Web Service Docker — image: n8nio/n8n)
```

### render.yaml (Bot Python)

```yaml
services:
  - type: web
    name: examy-bot
    runtime: python
    rootDir: apps/bot
    buildCommand: pip install -r requirements.txt
    startCommand: python bot.py
    envVars:
      - key: TELEGRAM_TOKEN
        sync: false
      - key: WORKERS_URL
        sync: false
      - key: WORKERS_KEY
        sync: false
      - key: BOT_SECRET
        sync: false
      - key: PRICE_BASIC
        value: "5000"
      - key: PRICE_PRO
        value: "10000"
      - key: PORT
        value: "10000"
```

### Solusi Free Tier Sleep

```
1. Bot Python pakai mode POLLING (run_polling) — lebih simpel untuk MVP
2. Bot juga expose Flask minimal hanya untuk:
   - GET /health          → UptimeRobot ping
   - POST /notify         → Terima notif dari Workers (payment + selesai)
3. Daftarkan UptimeRobot → ping /health setiap 10 menit
   → Render tidak pernah sleep
```

---

## 17. MVP SCOPE

### ✅ Ada di MVP

- [x] Telegram bot (ConversationHandler)
- [x] Upload PDF dan DOCX dari Telegram
- [x] Form data soal langsung di Telegram
- [x] Pilih paket Basic (Rp 5.000) / Pro (Rp 10.000)
- [x] Pembayaran via Midtrans Snap (semua metode)
- [x] Generate soal via Claude API (Sonnet)
- [x] Output PDF soal yang rapi
- [x] Kirim PDF langsung ke Telegram
- [x] Form Fillout (Paket Pro)
- [x] Kirim link Fillout ke Telegram (Paket Pro)
- [x] Database Cloudflare D1
- [x] Storage Cloudflare R2 (gratis)
- [x] Auto-delete file R2 setelah proses selesai
- [x] CI/CD auto-deploy ke Cloudflare via GitHub Actions

### ❌ Roadmap v2

- [ ] Dashboard web (Better Auth sudah siap di template)
- [ ] History order per guru
- [ ] Preview soal sebelum bayar
- [ ] Edit soal hasil generate
- [ ] Ekspor ke Word (.docx)
- [ ] Integrasi Google Classroom
- [ ] Referral / afiliasi

---

## 18. ERROR HANDLING

| Skenario | Penanganan |
|----------|-----------|
| File bukan PDF/DOCX | Bot tolak, minta format benar |
| File > 20MB | Info batas, minta kompres |
| PDF scan tanpa teks | n8n ekstraksi gagal → notif user pakai PDF berbasis teks |
| Form data tidak lengkap | Bot minta isi ulang field kosong |
| Workers API timeout dari bot | Retry 1x, jika gagal notif user coba lagi |
| Snap URL gagal dibuat | Retry 1x → jika gagal, notif user hubungi admin |
| Midtrans signature invalid | Workers return 400, tidak proses |
| Payment expire (1 jam) | Status `pending`, user mulai ulang |
| Double Midtrans callback | Cek `status = 'processing'` di D1 sebelum trigger n8n |
| AI gagal generate | n8n retry 2x → jika tetap gagal, set `failed`, notif user |
| Fillout API error (Pro) | Tetap kirim PDF, notif user form menyusul |

---

## 19. URUTAN DEVELOPMENT

### Sprint 1 — Fondasi Workers (Week 1–2)
```
1. Clone ifindev/fullstack-next-cloudflare → rename ke examy
2. Setup Cloudflare D1: buat database examy-db, jalankan migrasi skema
3. Setup Cloudflare R2: buat bucket examy-files + examy-files-dev
4. Buat API routes: /api/orders, /api/orders/[id]/upload-url
5. Deploy ke Cloudflare Workers (GitHub Actions)
6. Test: create order di D1, upload file ke R2 via presigned URL
```

### Sprint 2 — Bot Python (Week 3–4)
```
1. Buat bot di @BotFather → dapat token
2. Setup bot: /start, ConversationHandler skeleton
3. Handler upload file → panggil Workers API → upload ke R2
4. Parser form data soal (teks → dict)
5. Deploy ke Render + UptimeRobot
6. Test alur upload end-to-end
```

### Sprint 3 — Payment (Week 5–6)
```
1. Buat /api/orders/[id]/payment (create Midtrans Snap)
2. Bot kirim tombol inline (url=snap_url)
3. Buat /api/midtrans: verifikasi SHA-512 → trigger n8n
4. Buat /notify endpoint di bot Python
5. Test full payment Midtrans sandbox
6. Set Notification URL Midtrans ke Workers endpoint
```

### Sprint 4 — Core Engine n8n (Week 7–8)
```
1. Setup n8n di Render (Docker: n8nio/n8n)
2. Webhook → download file dari R2 presigned URL
3. Ekstrak teks PDF + DOCX
4. Claude API → generate soal → parse JSON
5. Build PDF dari HTML template → upload ke R2
6. POST callback ke /api/n8n-done → Workers notif bot → bot kirim PDF
```

### Sprint 5 — Paket Pro + Polish (Week 9–10)
```
1. Fillout API: buat form dari JSON soal
2. n8n kirim fillout_url di callback
3. Error handling lengkap
4. Cloudflare Cron Trigger: cleanup output R2 tiap hari
5. Test berbagai PDF (SD, SMP, SMA, Kuliah)
6. Soft launch ke 10–20 guru beta tester
```

---

## 20. CHECKLIST SEBELUM GO-LIVE

```
□ Midtrans: ganti sandbox → production di lib/midtrans.ts
□ Midtrans dashboard: set Notification URL → {WORKERS_URL}/api/midtrans
□ Cloudflare Workers: set semua secrets via wrangler secret put
□ Cloudflare D1: jalankan migration di production database
□ R2: pastikan bucket TIDAK public (hanya presigned URL)
□ UptimeRobot: aktifkan ping ke Render /health setiap 10 menit
□ Telegram: verifikasi bot sudah terima pesan (test /start)
□ Test transaksi nyata (Rp 5.000 + Rp 10.000) minimal 3x sebelum launch
□ Pasang Cloudflare Analytics untuk monitor request Workers
```

---

## 21. REFERENSI

- **Base template:** https://github.com/ifindev/fullstack-next-cloudflare
- **OpenNext Cloudflare:** https://opennext.js.org/cloudflare
- **Cloudflare D1:** https://developers.cloudflare.com/d1
- **Cloudflare R2:** https://developers.cloudflare.com/r2
- **Drizzle ORM (SQLite):** https://orm.drizzle.team/docs/get-started-sqlite
- **python-telegram-bot:** https://docs.python-telegram-bot.org
- **Midtrans Snap:** https://docs.midtrans.com/docs/snap-overview
- **Midtrans Python client:** https://github.com/Midtrans/midtrans-python-client
- **n8n docs:** https://docs.n8n.io
- **Anthropic Claude API:** https://docs.anthropic.com
- **Fillout API:** https://www.fillout.com/help/api
- **Better Auth:** https://www.better-auth.com/docs

---

## 22. SAMPLE OUTPUT PDF

> Bagian ini adalah **referensi wajib** untuk node n8n saat membangun PDF soal.
> Digunakan oleh: `[Code: Parse JSON soal]` dan `[Code: Build HTML template soal]`.

### 22.1 Struktur JSON Output Claude API

JSON berikut adalah contoh output yang harus dikembalikan Claude API setelah membaca materi.
Node n8n **wajib memvalidasi** bahwa response sesuai skema ini sebelum lanjut ke build PDF.

```json
{
  "meta": {
    "mata_pelajaran": "Fisika",
    "jenjang": "SMA",
    "kelas": "XI",
    "jumlah_soal": 30,
    "tipe": "pilihan_ganda",
    "kesulitan": "Sedang",
    "topik": "Gelombang Mekanik",
    "kunci_jawaban": true
  },
  "soal": [
    {
      "nomor": 1,
      "tipe": "pilihan_ganda",
      "pertanyaan": "Sebuah gelombang transversal merambat dengan persamaan y = 0,04 sin(2πt − πx) meter. Cepat rambat gelombang tersebut adalah...",
      "pilihan": {
        "A": "0,5 m/s",
        "B": "1 m/s",
        "C": "2 m/s",
        "D": "4 m/s",
        "E": "8 m/s"
      },
      "jawaban": "C",
      "penjelasan": "Dari persamaan y = A sin(ωt − kx), diperoleh ω = 2π dan k = π. Cepat rambat v = ω/k = 2π/π = 2 m/s."
    },
    {
      "nomor": 2,
      "tipe": "pilihan_ganda",
      "pertanyaan": "Dua gelombang bunyi dengan frekuensi 480 Hz dan 484 Hz dibunyikan secara bersamaan. Jumlah layangan yang terjadi setiap detiknya adalah...",
      "pilihan": {
        "A": "2 layangan/s",
        "B": "4 layangan/s",
        "C": "6 layangan/s",
        "D": "8 layangan/s",
        "E": "10 layangan/s"
      },
      "jawaban": "B",
      "penjelasan": "Jumlah layangan per detik = |f₁ − f₂| = |484 − 480| = 4 layangan/s."
    },
    {
      "nomor": 3,
      "tipe": "pilihan_ganda",
      "pertanyaan": "Tali sepanjang 2 m digetarkan sehingga membentuk gelombang stasioner dengan 3 simpul di antara kedua ujungnya. Panjang gelombang yang terbentuk adalah...",
      "pilihan": {
        "A": "0,4 m",
        "B": "0,8 m",
        "C": "1,0 m",
        "D": "1,2 m",
        "E": "1,6 m"
      },
      "jawaban": "B",
      "penjelasan": "3 simpul di antara kedua ujung berarti terdapat 4 segmen setengah gelombang. L = 4 × (λ/2) → λ = 2L/4 = 2×2/4 = 0,8 m."
    }
  ]
}
```

#### Aturan Validasi JSON (node Code n8n)

```javascript
// Validasi minimal sebelum lanjut ke build HTML
function validateJson(data) {
  if (!data.meta || !Array.isArray(data.soal)) throw new Error('Struktur JSON tidak valid')
  if (data.soal.length !== data.meta.jumlah_soal) throw new Error('Jumlah soal tidak sesuai')
  for (const s of data.soal) {
    if (!s.nomor || !s.pertanyaan || !s.jawaban) throw new Error(`Soal ${s.nomor} tidak lengkap`)
    if (s.tipe === 'pilihan_ganda' && !s.pilihan) throw new Error(`Soal ${s.nomor} tidak ada pilihan`)
  }
  return true
}
```

---

### 22.2 Spesifikasi Tampilan PDF (HTML Template)

PDF terdiri dari **2 halaman**:

| Halaman | Konten | Target Penerima |
|---------|--------|-----------------|
| **Halaman 1** | Header sekolah, info soal, identitas siswa, petunjuk, soal bernomor | Guru → cetak untuk siswa |
| **Halaman 2** | Kunci jawaban (tabel grid), pembahasan singkat per soal | Guru — pisahkan sebelum dibagikan |

#### Komponen Halaman 1 — Lembar Soal

```
┌─────────────────────────────────────────────────────────┐
│  [LOGO]  NAMA SEKOLAH — TAHUN PELAJARAN                 │  ← Header
│          ULANGAN HARIAN — {MATA PELAJARAN}   Kelas: ___ │
├──────────┬──────────────┬─────────────────┬─────────────┤
│ Mapel    │ Jenjang      │ Jenis Soal       │ Kesulitan  │  ← Info Bar
├──────────┴──────────────┴─────────────────┴─────────────┤
│  Nama Siswa: ___________  No.Absen: ___  Kelas: ___      │  ← Identitas
├─────────────────────────────────────────────────────────┤
│  PETUNJUK PENGERJAAN                                     │  ← Instruksi
│  1. Bacalah setiap soal dengan teliti...                 │
│  2. Pilih satu jawaban yang paling tepat (A–E)           │
│  ...                                                     │
├─────────────────────────────────────────────────────────┤
│  SOAL PILIHAN GANDA                                     │
│                                                          │
│  1. [teks pertanyaan]                                    │
│     A. [pilihan]    B. [pilihan]                         │  ← Soal (loop)
│     C. [pilihan]    D. [pilihan]                         │
│     E. [pilihan]                                         │
│  ────────────────── (garis pemisah putus-putus) ──────── │
│  2. ...                                                  │
│  ...                                                     │
├─────────────────────────────────────────────────────────┤
│  Hal. 1 dari 2                    Dibuat oleh Examy ✦   │  ← Footer
└─────────────────────────────────────────────────────────┘
```

#### Komponen Halaman 2 — Kunci Jawaban

```
┌─────────────────────────────────────────────────────────┐
│           📋 KUNCI JAWABAN & PEMBAHASAN SINGKAT          │
│   ⚠️ Khusus Guru — pisahkan sebelum dibagikan ke siswa   │
├──────────────────────────────────────────────────────────┤
│  KUNCI JAWABAN                                           │
│  ┌────┬────┬────┬────┬────┐                             │
│  │ No │ Jwb│ No │ Jwb│ No │  ← Tabel grid 5 kolom      │
│  ├────┼────┼────┼────┼────┤                             │
│  │  1 │  C │ 11 │  B │ 21 │                             │
│  │  2 │  B │ 12 │  D │ 22 │                             │
│  │  ... dst hingga nomor 30                              │
│  └────┴────┴────┴────┴────┘                             │
├──────────────────────────────────────────────────────────┤
│  PEMBAHASAN SINGKAT                                      │
│  No.1 [C] Dari persamaan y = A sin(ωt−kx)...            │  ← Loop penjelasan
│  No.2 [B] Jumlah layangan = |f₁−f₂| = 4/s...           │
│  ...                                                     │
├──────────────────────────────────────────────────────────┤
│  Hal. 2 dari 2                    Dibuat oleh Examy ✦   │
└─────────────────────────────────────────────────────────┘
```

#### CSS Kunci (untuk HTML-to-PDF renderer)

```css
/* Ukuran kertas: A4 portrait */
.page        { width: 210mm; min-height: 297mm; padding: 20mm 20mm 18mm 25mm; }
body         { font-family: 'Times New Roman', Times, serif; font-size: 12pt; }

/* Pilihan ganda: 2 kolom agar hemat halaman */
.choices     { display: grid; grid-template-columns: 1fr 1fr; gap: 3px 20px; }

/* Kunci jawaban: grid 5 kolom (No | Jwb | No | Jwb | No) */
.answer-grid { display: grid; grid-template-columns: repeat(5, 1fr); }

/* Halaman 2 selalu mulai di halaman baru */
.answer-key-page { page-break-before: always; }

/* Garis pemisah antar soal */
.q-divider   { border-top: 1px dashed #ccc; margin: 14px 0; }
```

---

### 22.3 Panduan Implementasi Node n8n

#### Node: "Code — Parse JSON soal"

```javascript
// Input: $json.claude_response (string JSON dari Claude API)
// Output: $json.soal_data (object tervalidasi)

const raw = $json.claude_response
const data = JSON.parse(raw)

// Validasi struktur
if (!data.meta || !Array.isArray(data.soal)) {
  throw new Error('JSON Claude tidak valid — retry diperlukan')
}

return [{ json: { soal_data: data } }]
```

#### Node: "Code — Build HTML template soal"

```javascript
// Input: $json.soal_data, $json.form_data
// Output: $json.html (string HTML siap convert ke PDF)

const d     = $json.soal_data
const meta  = d.meta

// ── Render tiap soal ──────────────────────────────────
function renderSoal(s) {
  if (s.tipe === 'pilihan_ganda') {
    const opts = Object.entries(s.pilihan)
      .map(([k, v]) => `<div class="choice"><span class="choice-letter">${k}.</span><span>${v}</span></div>`)
      .join('')
    return `
      <div class="question-block">
        <div class="question-header">
          <span class="q-number">${s.nomor}.</span>
          <span class="q-text">${s.pertanyaan}</span>
        </div>
        <div class="choices">${opts}</div>
      </div>
      <hr class="q-divider">`
  }
  if (s.tipe === 'essay') {
    return `
      <div class="question-block">
        <div class="question-header">
          <span class="q-number">${s.nomor}.</span>
          <span class="q-text">${s.pertanyaan}</span>
        </div>
        <div class="essay-lines"></div>
      </div>
      <hr class="q-divider">`
  }
}

// ── Render tabel kunci jawaban ────────────────────────
function renderKunci(soalList) {
  return soalList.map(s =>
    `<div class="grid-cell">${s.nomor}</div><div class="grid-cell answer">${s.jawaban}</div>`
  ).join('')
}

// ── Render pembahasan ─────────────────────────────────
function renderPembahasan(soalList) {
  return soalList.map(s => `
    <div class="explanation-block">
      <span class="exp-num">No. ${s.nomor}.</span>
      <span class="exp-answer">${s.jawaban}</span>
      ${s.penjelasan}
    </div>`
  ).join('')
}

// ── Rakit HTML final ──────────────────────────────────
const html = `<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<title>Soal ${meta.mata_pelajaran} — Examy</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:'Times New Roman',Times,serif; font-size:12pt; color:#1a1a1a; }
  .page { width:210mm; min-height:297mm; padding:20mm 20mm 18mm 25mm; }
  .header { display:flex; align-items:center; border-bottom:3px solid #1a1a1a; padding-bottom:10px; margin-bottom:6px; gap:14px; }
  .info-bar { display:grid; grid-template-columns:repeat(4,1fr); border:1.5px solid #1a1a1a; margin:10px 0 14px; }
  .info-item { padding:5px 8px; border-right:1px solid #1a1a1a; font-size:9.5pt; }
  .info-item:last-child { border-right:none; }
  .info-item .label { color:#555; font-size:8.5pt; display:block; }
  .info-item .value { font-weight:bold; }
  .identity-box { border:1.5px solid #1a1a1a; padding:7px 10px; margin-bottom:14px; display:flex; gap:20px; font-size:10pt; }
  .identity-field { display:flex; align-items:center; gap:6px; }
  .identity-field .line { border-bottom:1px solid #555; flex:1; min-width:100px; }
  .instructions { background:#fafafa; border-left:3px solid #555; padding:7px 10px; margin-bottom:16px; font-size:9.5pt; line-height:1.65; }
  .instructions ol { padding-left:16px; }
  .question-block { margin-bottom:14px; }
  .question-header { display:flex; gap:8px; margin-bottom:5px; }
  .q-number { font-weight:bold; min-width:22px; font-size:11pt; }
  .q-text { font-size:11pt; line-height:1.55; flex:1; }
  .choices { padding-left:30px; margin-top:5px; display:grid; grid-template-columns:1fr 1fr; gap:3px 20px; }
  .choice { display:flex; align-items:flex-start; gap:6px; font-size:10.5pt; }
  .choice-letter { font-weight:bold; min-width:14px; }
  .q-divider { border:none; border-top:1px dashed #ccc; margin:14px 0; }
  .essay-lines { border-bottom:1px solid #ccc; margin:6px 0 4px 30px; height:60px; }
  .answer-key-page { margin-top:30px; border-top:3px double #1a1a1a; padding-top:14px; page-break-before:always; }
  .answer-key-title { text-align:center; font-size:13pt; font-weight:bold; text-transform:uppercase; letter-spacing:1.5px; margin-bottom:12px; }
  .answer-key-note { background:#fff8e1; border:1px solid #f0c040; padding:6px 10px; font-size:9pt; margin-bottom:12px; }
  .answer-grid { display:grid; grid-template-columns:repeat(5,1fr); border:1.5px solid #1a1a1a; margin-bottom:16px; }
  .answer-grid .grid-header { background:#1a1a1a; color:#fff; font-size:9pt; font-weight:bold; text-align:center; padding:5px 4px; border-right:1px solid #555; }
  .answer-grid .grid-cell { border-top:1px solid #ccc; border-right:1px solid #ccc; padding:4px 6px; text-align:center; font-size:10pt; }
  .answer-grid .grid-cell.answer { font-weight:bold; }
  .explanation-block { margin-bottom:10px; font-size:10pt; line-height:1.6; }
  .exp-num { font-weight:bold; margin-right:4px; }
  .exp-answer { display:inline-block; background:#1a1a1a; color:#fff; font-weight:bold; padding:1px 7px; border-radius:2px; font-size:9.5pt; margin-right:6px; }
  .section-title { font-size:10pt; font-weight:bold; margin-bottom:6px; text-transform:uppercase; letter-spacing:0.5px; }
  .footer { margin-top:24px; border-top:1px solid #ccc; padding-top:6px; display:flex; justify-content:space-between; font-size:8.5pt; color:#777; }
  @media print { body{background:white;} .page{margin:0;box-shadow:none;} }
</style>
</head>
<body>
<div class="page">

  <div class="header">
    <div style="width:52px;height:52px;border-radius:50%;border:2px solid #1a1a1a;display:flex;align-items:center;justify-content:center;font-size:22px;background:#f0f0f0;flex-shrink:0;">🏫</div>
    <div style="flex:1;">
      <div style="font-size:10pt;">NAMA SEKOLAH — TAHUN PELAJARAN 2025/2026</div>
      <div style="font-size:15pt;font-weight:bold;text-transform:uppercase;">Ulangan Harian — ${meta.mata_pelajaran}</div>
    </div>
    <div style="text-align:right;font-size:9.5pt;line-height:1.6;color:#333;">
      Kelas&emsp;: ${meta.kelas || meta.jenjang}<br>
      Waktu&emsp;: 90 Menit<br>
      Tanggal : ………………
    </div>
  </div>

  <div class="info-bar">
    <div class="info-item"><span class="label">Mata Pelajaran</span><span class="value">${meta.mata_pelajaran}</span></div>
    <div class="info-item"><span class="label">Jenjang</span><span class="value">${meta.jenjang}${meta.kelas ? ' — Kelas ' + meta.kelas : ''}</span></div>
    <div class="info-item"><span class="label">Jenis Soal</span><span class="value">Pilihan Ganda (${meta.jumlah_soal} Soal)</span></div>
    <div class="info-item"><span class="label">Tingkat Kesulitan</span><span class="value">${meta.kesulitan}</span></div>
  </div>

  <div class="identity-box">
    <div class="identity-field"><span>Nama Siswa</span><div class="line"></div></div>
    <div class="identity-field"><span>No. Absen</span><div class="line" style="min-width:60px;"></div></div>
    <div class="identity-field"><span>Kelas</span><div class="line" style="min-width:70px;"></div></div>
    <div class="identity-field"><span>Nilai</span><div class="line" style="min-width:70px;"></div></div>
  </div>

  <div class="section-title">Petunjuk Pengerjaan</div>
  <div class="instructions">
    <ol>
      <li>Bacalah setiap soal dengan teliti sebelum menjawab.</li>
      <li>Pilih <strong>satu jawaban yang paling tepat</strong> dari pilihan A, B, C, D, atau E.</li>
      <li>Gunakan pensil 2B untuk mengisi lembar jawaban komputer (LJK).</li>
      <li>Hitamkan lingkaran jawaban dengan penuh dan jelas.</li>
      <li>Tidak diperbolehkan menggunakan kalkulator dan buku catatan.</li>
      <li>Periksa kembali jawaban Anda sebelum menyerahkan lembar jawaban.</li>
    </ol>
  </div>

  <div class="section-title">Soal Pilihan Ganda</div>
  ${d.soal.map(s => renderSoal(s)).join('')}

  <div class="footer">
    <span>Halaman 1 dari 2 — Soal ${meta.mata_pelajaran} | ${meta.topik || ''}</span>
    <span style="font-style:italic;color:#999;">Dibuat otomatis oleh <strong>Examy</strong> · examy.id</span>
  </div>

  <!-- HALAMAN 2 — KUNCI JAWABAN -->
  <div class="answer-key-page">
    <div class="answer-key-title">📋 Kunci Jawaban &amp; Pembahasan Singkat</div>
    <div class="answer-key-note">⚠️ <strong>Khusus Guru</strong> — Pisahkan halaman ini sebelum membagikan soal kepada siswa.</div>

    <div class="section-title">Kunci Jawaban</div>
    <div class="answer-grid">
      <div class="grid-header">No.</div>
      <div class="grid-header">Jawaban</div>
      <div class="grid-header">No.</div>
      <div class="grid-header">Jawaban</div>
      <div class="grid-header">No.</div>
      ${renderKunci(d.soal)}
    </div>

    <div class="section-title" style="margin-top:16px;">Pembahasan Singkat</div>
    ${renderPembahasan(d.soal)}

    <div class="footer">
      <span>Halaman 2 dari 2 — Kunci Jawaban | ${meta.mata_pelajaran}</span>
      <span style="font-style:italic;color:#999;">Dibuat otomatis oleh <strong>Examy</strong> · examy.id</span>
    </div>
  </div>

</div>
</body>
</html>`

return [{ json: { html } }]
```

#### Node: "HTTP — HTML to PDF"

```
Method : POST
URL    : https://[html-to-pdf-service]/convert
Body   : { html: {{ $json.html }}, options: { format: "A4", printBackground: true } }
Output : PDF binary (bytes)
```

> Rekomendasi service HTML-to-PDF yang kompatibel dengan n8n:
> - **PDFShift API** (cloud, free tier tersedia)

---

*Versi: 4.1.0 — Examy | Hybrid: Telegram Bot + Cloudflare Workers Backend*
*Basic Rp 5.000 / Pro Rp 10.000 | Diperbarui: April 2026*
