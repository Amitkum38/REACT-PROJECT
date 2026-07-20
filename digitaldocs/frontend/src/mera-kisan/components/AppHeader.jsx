import { Link } from 'react-router-dom';

export default function AppHeader({ backendOnline, ocrAvailable }) {
  return (
    <header className="border-b border-kisan-500/20 bg-gradient-to-r from-kisan-900 via-kisan-700 to-kisan-500 text-white shadow-lg">
      <div className="mx-auto flex max-w-[1600px] items-center justify-between px-6 py-4">
        <div className="flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-white/15 text-2xl backdrop-blur">
            🌾
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">Mera Kisan Card Generator</h1>
            <p className="text-sm text-green-100">
              Farmer Registry PDF → Printable Kisan Card
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <Link
            to="/user/dashboard"
            className="rounded-full bg-white/15 px-3 py-1 transition hover:opacity-100"
            style={{ opacity: 0.9 }}
          >
            ← Dashboard
          </Link>
          <span
            className={`inline-flex items-center gap-2 rounded-full px-3 py-1 ${
              backendOnline ? 'bg-white/20' : 'bg-red-500/80'
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                backendOnline ? 'bg-green-300' : 'bg-white'
              }`}
            />
            {backendOnline ? 'Backend Online' : 'Backend Offline'}
          </span>
          {ocrAvailable !== null && (
            <span className="hidden rounded-full bg-white/10 px-3 py-1 sm:inline">
              OCR: {ocrAvailable ? 'Ready' : 'Manual entry mode'}
            </span>
          )}
        </div>
      </div>
    </header>
  );
}
