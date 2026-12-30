// SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
// Copyright (C) 2026 Mustafa Keceli
interface Bar {
  /** Said in full on hover and to screen readers. */
  name: string;
  /** Under the bar, where there is room for it. */
  short: string;
  value: number | null;
  text: string;
}

/** Small bars for a handful of comparable values, from zero; the largest one is named. */
export function BarStrip({ caption, bars }: { caption: string; bars: Bar[] }) {
  const largest = bars.reduce<Bar | null>(
    (most, bar) => ((bar.value ?? 0) > (most?.value ?? 0) ? bar : most),
    null,
  );
  const top = largest?.value ?? 1;
  const every = Math.ceil(bars.length / 8);
  return (
    <figure className="p-4">
      <figcaption className="text-xs text-muted">{caption}</figcaption>
      <ol className="mt-5 flex h-28 items-stretch gap-0.5 border-b border-line">
        {bars.map((bar) => (
          <li
            key={bar.name}
            title={`${bar.name}: ${bar.text}`}
            className="group relative flex min-w-0 flex-1 items-end justify-center"
          >
            <span className="sr-only">{`${bar.name}: ${bar.text}`}</span>
            <span
              aria-hidden
              className="relative w-full max-w-6 rounded-t-[4px] bg-accent/70 group-hover:bg-accent"
              style={{ height: `${((bar.value ?? 0) / top) * 100}%` }}
            >
              {bar === largest && (
                <span className="absolute -top-4 left-1/2 -translate-x-1/2 whitespace-nowrap text-xs text-ink">
                  {bar.text}
                </span>
              )}
            </span>
          </li>
        ))}
      </ol>
      <div aria-hidden className="mt-1 flex h-4 gap-0.5 text-xs text-muted">
        {bars.map((bar, i) => (
          <span key={bar.name} className="relative min-w-0 flex-1">
            {i % every === 0 && (
              <span className="absolute left-1/2 -translate-x-1/2 whitespace-nowrap">
                {bar.short}
              </span>
            )}
          </span>
        ))}
      </div>
    </figure>
  );
}
