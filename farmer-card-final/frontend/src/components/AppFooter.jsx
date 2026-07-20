const LINKEDIN_URL = 'https://www.linkedin.com/in/amit-kumar-17854165/';

export default function AppFooter() {
  return (
    <footer className="border-t border-kisan-500/15 bg-white/60 px-4 py-5 text-center text-sm text-gray-600">
      <p className="text-gray-500">© 2026. All Rights Reserved.</p>
      <p className="mt-1.5">
        Designed &amp; Developed by{' '}
        <a
          href={LINKEDIN_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="font-semibold text-kisan-700 underline decoration-kisan-500/40 underline-offset-2 transition hover:text-kisan-900 hover:decoration-kisan-700"
        >
          Amit Kumar
        </a>
      </p>
    </footer>
  );
}
