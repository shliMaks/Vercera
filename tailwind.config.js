/** @type {import('tailwindcss').Config} */

const generatePixels = (max) => {
  const result = {};
  for (let i = 0; i <= max; i++) {
    result[`${i}px`] = `${i}px`;
  }
  return result;
};

const generateOpacities = () => {
  const result = {};
  for (let i = 1; i < 100; i++) {
    result[i] = (i / 100).toString();
  }
  return result;
};

module.exports = {
  content: ["./templates/**/*.html", "./static/js/**/*.js"],
  theme: {
    extend: {
      borderRadius: {
        "10px": "10px",
        "14px": "14px",
        "20px": "20px",
      },

      width: {
        "90%": "90%",
      },

      keyframes: {
        fadeIn: {
          "0%": { opacity: "0", transform: "translateY(5px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },

      animation: {
        "fade-in-short": "fadeIn 0.3s ease",
        "fade-in-long": "fadeIn 0.4s ease",
      },

      maxWidth: {
        "85%": "85%",
      },

      letterSpacing: {
        "0.5px": "0.5px",
        "1px": "1px",
        "1.5px": "1.5px",
        "5px": "5px",
      },

      fontSize: {
        ...generatePixels(100),
        "140px": "140px",
      },
      spacing: {
        ...generatePixels(100),
        "200px": "200px",
        "220px": "220px",
        "400px": "400px",
        "500px": "500px",
        "600px": "600px",

        "90%": "90%",
      },
      opacity: {
        ...generateOpacities(),
      },

      colors: {
        "bg-dark": "#0d0a11", // твій --bg-color
        "bg-main-content": "#120f18", // твій --bg-main-content
        "card-bg": "#1d1926",
        primary: "#9c14af",
        "primary-hover": "#b525ca",
        "text-main": "#e0e0e0",
        "text-muted": "#8d8a93",
        "btn-know-bg": "#4a1f68",
        "btn-know-bg-hover": "#59267c",
        "btn-dontknow-bg": "#322d3d",
        "btn-dontknow-bg-hover": "#3f394c",
        "dropdown-menu-bg": "#1a1622",
        "delete-btn": "#ff4d4f",
        "delete-btn-bg": "rgba(244, 77, 69, 0.15)",
        "stats-number": "#00d2ff",
        essential: "rgb(34,197,94)",
        advanced: "rgb(59,130,246)",
        literary: "rgb(249,115,22)",
        rare: "rgb(107,114,128)",
      },

      fontFamily: {
        sans: ["Inter", "sans-serif"],
      },
    },
  },
  plugins: [],
};
