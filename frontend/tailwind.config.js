/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Instrument Sans"', "system-ui", "sans-serif"],
        serif: ['"Newsreader"', "Georgia", "serif"],
      },
      colors: {
        ink: { DEFAULT: "#16222B", soft: "#22313C", mute: "#566873" },
        paper: "#F3F6F5",
        line: "#DCE3E1",
        accent: { DEFAULT: "#2F4FD0", dark: "#243DA6", tint: "#E8EDFB" },
        weak: { DEFAULT: "#B02F2F", bar: "#D64545", tint: "#FBEAEA" },
        medium: { DEFAULT: "#8A6400", bar: "#E0A800", tint: "#FBF3D9" },
        strong: { DEFAULT: "#1B7550", bar: "#2E9E6B", tint: "#E3F4EC" },
        idle: { DEFAULT: "#566873", bar: "#9AA7AF", tint: "#EDF1F2" },
      },
    },
  },
  plugins: [],
};
