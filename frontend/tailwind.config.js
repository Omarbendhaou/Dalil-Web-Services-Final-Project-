/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#FAF8F4",
        surface: "#FFFFFF",
        ink: "#121619",
        stone: "#4A5562",
        hairline: "#E4DDD3",
        cobalt: {
          DEFAULT: "#0F4C81",
          hover: "#0A375F",
          soft: "#EBF3FA",
        },
        emeraldProof: {
          DEFAULT: "#0E7C5B",
          soft: "#EAF7F2",
        },
        saffron: {
          DEFAULT: "#9A5B00",
          soft: "#FDF4E3",
        },
        terracotta: {
          DEFAULT: "#B42318",
          soft: "#FDECEC",
        },
      },
      fontFamily: {
        display: ['"Space Grotesk"', "system-ui", "sans-serif"],
        sans: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
