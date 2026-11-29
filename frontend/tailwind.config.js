/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          app: '#F8FAFC',
          surface: '#FFFFFF',
          subtle: '#F1F5F9',
        },
        brand: {
          primary: '#2563EB',
          'primary-light': '#EFF6FF',
          accent: '#0284C7',
        },
        profit: {
          green: '#059669',
          light: '#ECFDF5',
        },
        loss: {
          red: '#DC2626',
          light: '#FEF2F2',
        },
        warn: {
          amber: '#D97706',
          light: '#FFFBEB',
        },
        border: {
          light: '#E2E8F0',
        }
      },
      fontFamily: {
        sans: ['Inter', 'sans-serif'],
        heading: ['Plus Jakarta Sans', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      }
    },
  },
  plugins: [],
}
