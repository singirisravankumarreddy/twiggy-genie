import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#F04E23",
          hover: "#D93E16",
          soft: "#FFF1EC",
          border: "#FCD5C9",
        },
        cream: {
          DEFAULT: "#FFFDF9",
          subtle: "#F7F2EA",
          card: "#FFFFFF",
        },
        ink: {
          DEFAULT: "#1C1917",
          secondary: "#57534E",
          muted: "#78716C",
        },
      },
      fontFamily: {
        sans: ["var(--font-plus-jakarta)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        soft: "0 2px 12px -2px rgba(28, 25, 23, 0.06), 0 1px 4px -1px rgba(28, 25, 23, 0.04)",
        lift: "0 12px 28px -8px rgba(28, 25, 23, 0.12), 0 4px 10px -4px rgba(28, 25, 23, 0.05)",
      },
    },
  },
  plugins: [],
};

export default config;
