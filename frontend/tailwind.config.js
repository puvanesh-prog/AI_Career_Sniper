/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#0B0F17",
        panel: "#131B29",
        borderline: "#243044",
      },
    },
  },
  plugins: [],
};
