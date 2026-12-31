// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Config } from "tailwindcss";

// Every colour comes from src/design/tokens.css; pages never name a raw colour.
const token = (name: string) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    colors: {
      transparent: "transparent",
      current: "currentColor",
      canvas: token("canvas"),
      surface: token("surface"),
      raised: token("raised"),
      line: token("line"),
      ink: token("ink"),
      muted: token("muted"),
      accent: token("accent"),
      "on-accent": token("on-accent"),
      ok: token("ok"),
      wait: token("wait"),
      fail: token("fail"),
      info: token("info"),
    },
    fontSize: {
      xs: ["12px", "16px"],
      sm: ["14px", "20px"],
      base: ["16px", "24px"],
      lg: ["20px", "28px"],
      xl: ["28px", "36px"],
    },
    borderRadius: { none: "0", DEFAULT: "8px", full: "9999px" },
    extend: {
      // the size a thumb hits; a rem is 14px here
      spacing: { thumb: "44px" },
      fontFamily: { sans: "var(--font-sans)" },
      transitionDuration: { DEFAULT: "150ms" },
    },
  },
  plugins: [],
} satisfies Config;
