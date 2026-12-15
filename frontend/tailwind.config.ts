import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "Segoe UI", "Arial", "sans-serif"],
        mono: ["var(--font-mono)", "Consolas", "monospace"],
      },
      colors: {
        studio: {
          bg: "#EEF2F6",
          canvas: "#E6ECF3",
          surface: "#FFFFFF",
          border: "#DCE3EC",
          ink: "#0F2942",
          muted: "#52657A",
          primary: "#1D4ED8",
          gold: "#B87D00",
        },
      },
      boxShadow: {
        card: "0 1px 2px rgba(15, 41, 66, 0.05), 0 6px 20px rgba(15, 41, 66, 0.04)",
        float: "0 10px 32px rgba(15, 41, 66, 0.12)",
      },
    },
  },
  plugins: [],
};

export default config;
