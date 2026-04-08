# AI Agent Frontend

Enterprise-grade AI Agent frontend built with Next.js 14, TypeScript, Tailwind CSS, and Shadcn/UI.

## Getting Started

1. Install dependencies:

```bash
npm install
```

2. Copy the environment file:

```bash
cp .env.example .env.local
```

3. Update `.env.local` with your API URL:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

4. Run the development server:

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## Tech Stack

- **Framework**: Next.js 14 (App Router)
- **Language**: TypeScript (strict mode)
- **Styling**: Tailwind CSS + Shadcn/UI + CSS Variables
- **State Management**: Zustand
- **Forms**: React Hook Form + Zod
- **Charts**: Recharts
- **Icons**: Lucide React
- **Animations**: Framer Motion

## Project Structure

```
frontend/
├── app/                    # Next.js App Router pages
│   ├── (auth)/            # Auth pages (login, register)
│   ├── (dashboard)/       # Dashboard pages
│   │   ├── admin/         # Admin pages
│   │   ├── chat/          # Chat interface
│   │   └── dashboard/     # Dashboard home
├── components/
│   ├── chat/              # Chat components
│   ├── layout/            # Layout components
│   └── ui/                # Shadcn UI components
├── hooks/                 # Custom React hooks
├── lib/
│   ├── api/               # API client modules
│   ├── stores/            # Zustand state stores
│   ├── types/             # TypeScript types
│   └── utils.ts           # Utility functions
```

## Features

- Real-time SSE streaming chat interface
- Session management with conversation history
- Live tool call monitoring
- Memory panel for agent memory
- File change viewer with diff display
- Admin dashboard with user management
- Audit logs with CSV export
- Statistics with Recharts visualizations
- Full Chinese localization
