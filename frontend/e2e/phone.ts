// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
import type { Page } from "@playwright/test";

export const PHONE = { width: 390, height: 844 };

/** What sticks out of the screen, without what scrolls inside its own card. */
export const wider = (page: Page) =>
  page.evaluate(() => {
    const main = document.querySelector("main")!;
    const root = document.documentElement;
    if (main.scrollWidth <= main.clientWidth && root.scrollWidth <= root.clientWidth) return [];
    const held = (element: Element | null): boolean =>
      element !== null &&
      element !== main &&
      (getComputedStyle(element).overflowX !== "visible" || held(element.parentElement));
    return [...document.querySelectorAll("body *")]
      .filter((e) => e.getBoundingClientRect().right > root.clientWidth + 1)
      .filter((e) => !held(e.parentElement))
      .map((e) => `${e.tagName} ${e.className}`.slice(0, 120))
      .slice(0, 4);
  });

/** Buttons, links and fields of the page too small for a thumb, except in tables and texts. */
export const small = (page: Page) =>
  page.evaluate(() =>
    [...document.querySelectorAll("main button, main input, main select, header button, dialog button")]
      .filter((e) => !e.closest("table") && e.checkVisibility())
      .filter((e) => !["checkbox", "radio", "hidden", "file"].includes((e as HTMLInputElement).type))
      .filter((e) => e.getBoundingClientRect().height < 43)
      .map((e) => `${e.tagName} ${e.getAttribute("aria-label") ?? e.textContent}`),
  );
