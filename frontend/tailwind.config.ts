import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        bw: {
          bg: "#0B1020",
          surface: "#111827",
          card: "#172033",
          border: "#263248",
          indigo: "#6366F1",
          sky: "#38BDF8",
          success: "#22C55E",
          warn: "#F59E0B",
          text: "#F8FAFC",
          secondary: "#94A3B8",
          muted: "#64748B",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        glow: "0 0 40px -12px rgba(99, 102, 241, 0.35)",
        card: "0 10px 30px -15px rgba(2, 6, 23, 0.7)",
      },
    },
  },
  plugins: [],
};

export default config;
