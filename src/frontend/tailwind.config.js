/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        terminal: {
          bg: '#070b14',
          surface: '#0d1424',
          card: '#111a2e',
          border: '#1e293b',
          accent: '#38bdf8',
        },
      },
    },
  },
  plugins: [],
};
