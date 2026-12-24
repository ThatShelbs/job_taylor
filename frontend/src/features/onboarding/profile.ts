import type { Prefill } from "@/features/resume/components/ResumeFlow";
import type { Profile, ResumeStructure } from "@/lib/api/types";
import { uid } from "@/lib/utils";

export type Contact = Profile["contact"];

/** The saved contact details, with the resume filling in what's missing. */
export function fillContact(contact: Contact, found: Prefill | null): Contact {
  const pick = (k: keyof Contact) => contact[k].trim() || found?.[k] || "";
  return { name: pick("name"), email: pick("email"), phone: pick("phone"), location: pick("location"), linkedin: pick("linkedin") };
}

export function contactProblems(c: Contact): { name?: string; email?: string } {
  return {
    ...(c.name.trim() ? {} : { name: "Add your name. It goes at the top of every resume." }),
    ...(/\S+@\S+\.\S+/.test(c.email) ? {} : { email: c.email.trim() ? "Check this email address." : "Add your email so employers can reach you." }),
  };
}

/** Skills listed on the confirmed resume, one by one, without group labels such as "Languages:". */
export function resumeSkills(resume: ResumeStructure | null): string[] {
  const listsSkills = /\b(skills|abilities|expertise|competencies|proficiencies|software|tools|technologies)\b/i;
  const lines = (resume?.other_sections ?? []).filter((s) => listsSkills.test(s.title)).flatMap((s) => s.lines);
  const items = lines.flatMap((line) => line.replace(/^[^:]{1,29}:(?=.*\S)/, "").split(/[;|•·]|,(?![^(]*\))/));
  return [...new Set(items.map((i) => i.trim()).filter((i) => i.length > 1 && i.length <= 60))];
}

/** A first profile: what the confirmed resume says, plus anything true the person added to it. */
export function firstProfile(contact: Contact, resume: ResumeStructure | null, extras: string[]): Profile {
  const items = extras.filter((t) => t.trim());
  return {
    contact,
    sections: [
      ...(items.length ? [{ id: uid(), title: "Accomplishments", items }] : []),
      { id: uid(), title: "Skills", items: resumeSkills(resume) },
      ...["Software/Tools", "Projects", "Recent Awards"].map((title) => ({ id: uid(), title, items: [] })),
    ],
  };
}
