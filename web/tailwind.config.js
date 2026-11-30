/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', '"Inter"', 'system-ui', 'sans-serif'],
      },
      colors: {
        canvas: '#F3EFEA',
        warmcard: '#FFFFFF',
        ambercard: '#F9D65C',
        ink: '#171717',
        muted: '#78716C',
      },
      boxShadow: {
        soft: '0 12px 36px -12px rgba(28, 25, 23, 0.08), 0 2px 8px -2px rgba(28, 25, 23, 0.04)',
        float: '0 20px 50px -15px rgba(28, 25, 23, 0.14), 0 4px 12px -4px rgba(28, 25, 23, 0.05)',
      },
    },
  },
  plugins: [],
}
