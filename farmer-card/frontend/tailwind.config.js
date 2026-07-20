/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        kisan: {
          50: '#E8F5E9',
          100: '#C8E6C9',
          500: '#2E7D32',
          700: '#1B5E20',
          900: '#0D3B12',
        },
        gold: '#F9A825',
      },
      fontFamily: {
        sans: ['Segoe UI', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
