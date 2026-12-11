/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        obsidian: {
          950: '#07080d',
          900: '#0d0f17',
          800: '#151926',
          700: '#1e2436',
          600: '#2a324a',
        },
        crimson: {
          500: '#e11d48',
          600: '#be123c',
          400: '#fb7185',
        },
        amberwave: {
          400: '#fbbf24',
          500: '#f59e0b',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Outfit', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
