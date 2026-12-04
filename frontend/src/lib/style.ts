import type { ResolvedStyle, SectionKey, StyleOptions } from "@/lib/api/types";

/** Color helpers mirroring pipeline/render/templates.py (tint, contrast_ratio). */

export function tint(hex: string, amount: number): string {
  const h = hex.replace(/^#/, "");
  return [0, 2, 4]
    .map((i) => {
      const c = parseInt(h.slice(i, i + 2), 16);
      return Math.round(c + (255 - c) * amount)
        .toString(16)
        .padStart(2, "0");
    })
    .join("")
    .toUpperCase();
}

export function contrastRatio(hex: string, background = "FFFFFF"): number {
  const luminance = (value: string) => {
    const h = value.replace(/^#/, "");
    const [r, g, b] = [0, 2, 4].map((i) => {
      const c = parseInt(h.slice(i, i + 2), 16) / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const [a, b] = [luminance(hex), luminance(background)].sort((x, y) => y - x);
  return (a + 0.05) / (b + 0.05);
}

export const isHex = (value: string) => /^#?[0-9a-f]{6}$/i.test(value.trim());


export type SectionRow = { key: SectionKey; label: string; visible: boolean };

/**
 * The section list a style resolves to, given the template's own (default)
 * sections: mirrors resolve_sections() in templates.py. Used where the server's
 * resolved style isn't at hand yet (Settings, a pending change).
 */
export function effectiveSections(templateSections: ResolvedStyle["sections"], options: Partial<StyleOptions>): SectionRow[] {
  const defaults = new Map(templateSections.map((s) => [s.key, s]));
  const chosen = (options.sections ?? []).filter((c) => defaults.has(c.key));
  const named = new Set(chosen.map((c) => c.key));
  return [
    ...chosen.map((c) => ({ key: c.key, label: c.label || defaults.get(c.key)!.label, visible: c.visible !== false })),
    ...templateSections.filter((s) => !named.has(s.key)).map((s) => ({ ...s })),
  ];
}

/** Rows back into options: only labels that differ from the template's are stored. */
export function sectionsToOptions(rows: SectionRow[], templateSections: ResolvedStyle["sections"]): StyleOptions["sections"] {
  const defaults = new Map(templateSections.map((s) => [s.key, s.label]));
  return rows.map((r) => ({ key: r.key, visible: r.visible, label: r.label === defaults.get(r.key) ? null : r.label }));
}
