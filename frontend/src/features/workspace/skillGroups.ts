export interface SkillGroup {
  label: string;
  skills: string[];
}

const key = (s: string) => s.replace(/\s*\([^)]*\)/g, "").trim().toLowerCase();
const PEOPLE = /\b(?:lead|leading|leader\w*|people|teams?|stakeholder|communicat|collaborat|partner|influenc|mentor|coach)/i;
const byName = (a: string, b: string) => a.localeCompare(b, undefined, { sensitivity: "base" });

/** Mirrors consistent_skill_groups() in pipeline/skill_lists.py: groups reconciled with the
 * current skills list (removed skills drop out, new ones join the smallest group of their
 * sort, so a tool isn't filed under "Team Leadership"), each alphabetical. Null means render one flat line. */
export function reconcileSkillGroups(groups: SkillGroup[] | null | undefined, skills: string[]): SkillGroup[] | null {
  if (!groups?.length) return null;
  const wanted = new Map(skills.map((s) => [key(s), s] as const));
  const kept = new Set<string>();
  const rebuilt: SkillGroup[] = [];
  for (const g of groups) {
    const items: string[] = [];
    for (const s of g.skills) {
      const k = key(s);
      if (wanted.has(k) && !kept.has(k)) {
        kept.add(k);
        items.push(wanted.get(k)!);
      }
    }
    if (items.length) rebuilt.push({ label: g.label, skills: items });
  }
  if (rebuilt.length < 2) return null;
  for (const [k, s] of wanted) {
    if (kept.has(k)) continue;
    const same = rebuilt.filter((g) => PEOPLE.test(g.label) === PEOPLE.test(s));
    const smallest = (same.length ? same : rebuilt).reduce((a, b) => (b.skills.length < a.skills.length ? b : a));
    smallest.skills.push(s);
  }
  return rebuilt.map((g) => ({ label: g.label, skills: [...g.skills].sort(byName) }));
}
