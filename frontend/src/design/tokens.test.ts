// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const css = readFileSync("src/design/tokens.css", "utf-8");
type Rgb = [number, number, number];

function theme(name: string): Map<string, Rgb> {
  const block = css.split(`data-theme="${name}"`)[1]?.split("}")[0] ?? "";
  return new Map(
    [...block.matchAll(/--([\w-]+): (\d+) (\d+) (\d+);/g)].map((m) => [
      m[1] as string,
      [Number(m[2]), Number(m[3]), Number(m[4])],
    ]),
  );
}

function luminance(rgb: Rgb): number {
  const [r, g, b] = rgb.map((value) => {
    const c = value / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  }) as Rgb;
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: Rgb, b: Rgb): number {
  const [high, low] = [luminance(a), luminance(b)].toSorted((x, y) => y - x) as [number, number];
  return (high + 0.05) / (low + 0.05);
}

const mix = (over: Rgb, under: Rgb, alpha: number) =>
  over.map((c, i) => c * alpha + (under[i] as number) * (1 - alpha)) as Rgb;

describe.each(["light", "dark"])("%s theme meets WCAG AA", (name) => {
  const tokens = theme(name);
  const get = (key: string) => tokens.get(key) as Rgb;

  it.each(["ink", "muted", "accent", "ok", "wait", "fail", "info"])("%s on surfaces", (key) => {
    for (const surface of ["canvas", "surface", "raised"]) {
      expect(contrast(get(key), get(surface)), `${key} on ${surface}`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it.each(["accent", "ok", "wait", "fail", "info"])("%s on its own 12 %% tint", (key) => {
    const tint = mix(get(key), get("surface"), 0.12);
    expect(contrast(get(key), tint)).toBeGreaterThanOrEqual(4.5);
  });

  it("text on the accent colour", () => {
    expect(contrast(get("on-accent"), get("accent"))).toBeGreaterThanOrEqual(4.5);
  });
});
