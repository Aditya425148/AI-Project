This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Local voice transcription

Voice input uses the OpenAI Realtime Transcription API through the FastAPI
proxy in `backend/`. The OpenAI key stays on the backend and is never exposed
to the browser.

```powershell
# Terminal 1: frontend
Copy-Item .env.example .env.local
npm run dev

# Terminal 2: backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item ..\.env.example .env
# Edit backend/.env and set OPENAI_API_KEY
uvicorn app.main:app --reload --port 8000
```

The frontend connects to `NEXT_PUBLIC_TRANSCRIPTION_WS_URL` and sends mono
24 kHz PCM16 microphone frames. The backend configures `gpt-live-transcribe`
with Hindi/English language hints, forwards partial deltas, and commits the
complete audio buffer before returning the final transcript.

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
