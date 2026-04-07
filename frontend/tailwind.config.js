export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: {
          primary: '#0B0F0C',
          secondary: '#111714',
          card: '#151A17',
        },
        brand: {
          primary: '#00FF94',
          soft: '#1AFFA3',
          accent: '#A3FFCC',
        },
        verdict: {
          true: '#00FF94',
          false: '#FF4D4F',
          misleading: '#FFD166',
          unknown: '#6B7280',
        },
        text: {
          main: '#E8FFF4',
          secondary: '#9FB3A8',
          muted: '#6B7280',
        },
      },
    },
  },
  plugins: [],
}
