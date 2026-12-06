/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        graphite: {
          950: '#0b0d10',
          900: '#111419',
          850: '#161a21',
          800: '#1c212b',
          700: '#2a313e',
          600: '#3a4454',
          400: '#7f8b9d',
          300: '#a7b1c0',
          100: '#e2e6ed',
        },
        amber: {
          500: '#f59e0b',
          400: '#fbbf24',
          600: '#d97706',
        },
        emerald: {
          muted: '#2e7d5b',
          soft: '#3ba175',
        },
        crimson: {
          muted: '#9e3b3b',
          soft: '#cf5151',
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'Consolas', 'monospace'],
      }
    },
  },
  plugins: [],
}
