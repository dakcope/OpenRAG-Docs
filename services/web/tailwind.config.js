/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/app/**/*.{js,ts,jsx,tsx}", "./src/components/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#080b17",
        panel: "#11182b",
        panelSoft: "#161f36",
        accent: "#4ecdc4",
        accentStrong: "#2ec4b6"
      },
      boxShadow: {
        glow: "0 20px 60px rgba(78,205,196,0.14)"
      }
    }
  },
  plugins: []
};
