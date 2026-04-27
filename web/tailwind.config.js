/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: {
          DEFAULT: "#1e40af",
          lt: "#eff6ff",
          50: "#eff6ff",
          100: "#dbeafe",
          500: "#3b82f6",
          600: "#2563eb",
          700: "#1d4ed8",
          800: "#1e40af",
          900: "#1e3a8a",
        },
        ok: {
          DEFAULT: "#059669",
          lt: "#d1fae5",
        },
        danger: {
          DEFAULT: "#dc2626",
          lt: "#fee2e2",
        },
        warn: {
          DEFAULT: "#d97706",
          lt: "#fef3c7",
        },
        surf: "#f8fafc",
        sb: "#0f172a",
      },
      fontFamily: {
        sans: [
          "Inter",
          "system-ui",
          "-apple-system",
          "sans-serif",
        ],
      },
    },
  },
  plugins: [],
};
