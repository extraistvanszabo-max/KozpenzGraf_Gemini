/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // KözpénzGráf kockázati szín paletta
        risk: {
          low: "#22c55e",
          medium: "#f59e0b",
          high: "#ef4444",
          unknown: "#6b7280",
        },
      },
    },
  },
  plugins: [],
};
