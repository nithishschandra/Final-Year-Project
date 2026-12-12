/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        surface: {
          950: '#0b0d10',
          900: '#111418',
          800: '#171b21',
          700: '#1f242c',
        },
        accent: {
          DEFAULT: '#6d8cff',
          muted: '#3b4f8a',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
