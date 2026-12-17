import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#05090c",
          900: "#080e13",
          850: "#0b1319",
          800: "#0f1a21",
          700: "#16252e",
          600: "#20343f",
        },
        money: {
          DEFAULT: "#f5b642",
          dim: "#c58f2b",
          soft: "#f8cd7a",
        },
        risk: {
          DEFAULT: "#2dd4bf",
          dim: "#1b9a8b",
          soft: "#7de6d8",
        },
        alert: "#ef4444",
        mist: "#d9e4ea",
        muted: "#8298a4",
        faint: "#4d6270",
      },
      fontFamily: {
        sans: [
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
        mono: [
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Consolas",
          "Liberation Mono",
          "monospace",
        ],
      },
      boxShadow: {
        panel: "0 1px 0 rgba(255,255,255,0.02) inset, 0 12px 32px -20px rgba(0,0,0,0.9)",
      },
    },
  },
  plugins: [],
};

export default config;
