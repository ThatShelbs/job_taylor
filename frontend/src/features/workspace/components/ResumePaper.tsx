/**
 * An instant HTML approximation of the .docx, so edits show up while you type.
 * The look comes from the server's resolved style (the same spec the .docx
 * builder renders with), so templates and options can't drift from the file.
 * The exact output is always the rendered PDF; this only mirrors its fonts,
 * spacing, section order and structure closely enough to judge flow.
 */
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import type { Draft } from "../draft";
import { reconcileSkillGroups } from "../skillGroups";
import type { ResolvedStyle, SectionKey } from "@/lib/api/types";
import { tint } from "@/lib/style";

const PAGE_W = 816; // 8.5in at 96dpi
const PAGE_H = 1056;

/** Used only until the project's resolved style has loaded. */
export const FALLBACK_LOOK: ResolvedStyle = {
  key: "classic", label: "Classic", font: "Calibri", font_stack: "Calibri, Carlito, 'Segoe UI', sans-serif",
  body_size: 10.5, name_size: 22, contact_size: 9.5, section_size: 11.5, entry_title_size: 10,
  ink: "1F2A44", accent: "1F2A44", muted: "444444", rule_color: "1F2A44", rule_size: 6, rule_style: "under",
  name_rule: false, margin_tb: 0.55, margin_lr: 0.75, name_align: "center", name_small_caps: false,
  section_all_caps: true, section_small_caps: false, section_space_before: 12, section_space_after: 4,
  body_space_after: 4, bullet_space_after: 3, bullet_indent: 0.2, job_space_after: 8, contact_space_after: 10,
  entry_layout: "company_first", skills_layout: "grouped_stacked", page_target: "auto", density: "standard",
  sections: [
    { key: "summary", label: "Summary", visible: true },
    { key: "education", label: "Education", visible: true },
    { key: "experience", label: "Experience", visible: true },
    { key: "skills", label: "Skills", visible: true },
  ],
};

const pt = (n: number) => `${(n * 4) / 3}px`;
const hex = (h: string) => `#${h.replace(/^#/, "")}`;

export function headingRuleStyle(L: ResolvedStyle): CSSProperties {
  const rule = L.rule_color ? hex(L.rule_color) : null;
  switch (L.rule_style) {
    case "under":
      return rule ? { borderBottom: `${Math.max(0.75, (L.rule_size / 8) * 1.33)}px solid ${rule}`, paddingBottom: 2 } : {};
    case "double":
      return rule ? { borderBottom: `3px double ${rule}`, paddingBottom: 2 } : {};
    case "left_bar":
      return { borderLeft: `${Math.max(3, (Math.max(L.rule_size, 18) / 8) * 1.33)}px solid ${hex(L.ink)}`, paddingLeft: 8 };
    case "band":
      return { background: hex(tint(L.ink, 0.86)), padding: "1px 4px" };
    default:
      return {};
  }
}

export function ResumePaper({ draft, look }: { draft: Draft; look?: ResolvedStyle | null }) {
  const L = look ?? FALLBACK_LOOK;
  const skillGroups = reconcileSkillGroups(draft.skill_groups, draft.skills ?? []);
  const wrap = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0.7);
  const [height, setHeight] = useState(PAGE_H);

  useEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setScale(Math.min(1.25, e.contentRect.width / PAGE_W)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Track the content's natural (unscaled) height so the scaled box fits it.
  useEffect(() => {
    const el = inner.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setHeight(Math.max(PAGE_H, el.scrollHeight)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const c = draft.contact;
  const contact = [c.email, c.phone, c.location, c.linkedin].filter(Boolean).join(" | ");
  const sectionStyle: CSSProperties = {
    color: hex(L.ink),
    fontSize: pt(L.section_size),
    fontWeight: 700,
    textTransform: L.section_all_caps ? "uppercase" : "none",
    fontVariant: L.section_small_caps ? "small-caps" : "normal",
    marginTop: pt(L.section_space_before),
    marginBottom: pt(L.section_space_after),
    ...headingRuleStyle(L),
  };
  const row: CSSProperties = { display: "flex", justifyContent: "space-between", gap: 12, fontWeight: 700 };
  const muted = hex(L.muted);
  const bulletList = (items: { key: string | number; text: string }[], lastGap: number) => (
    <ul style={{ margin: 0, paddingLeft: L.bullet_indent * 96 - 2, listStyle: "disc" }}>
      {items.map((b, i) => (
        <li key={b.key} style={{ marginBottom: pt(i === items.length - 1 ? lastGap : L.bullet_space_after), paddingLeft: 2 }}>
          {b.text}
        </li>
      ))}
    </ul>
  );
  const pages = Math.ceil(height / PAGE_H);

  const renderers: Record<SectionKey, (label: string) => ReactNode> = {
    summary: (label) =>
      draft.summary.trim() ? (
        <>
          <div style={sectionStyle}>{label}</div>
          <p style={{ margin: 0, marginBottom: pt(L.body_space_after) }}>{draft.summary}</p>
        </>
      ) : null,
    education: (label) =>
      draft.education?.length ? (
        <>
          <div style={sectionStyle}>{label}</div>
          {draft.education.map((e, i) => (
            <div key={i} style={{ marginBottom: pt(L.body_space_after >= 4 ? 6 : 3) }}>
              <div style={row}>
                <span>{[e.institution, e.location].filter(Boolean).join(" | ")}</span>
                <span style={{ fontWeight: 400, color: muted }}>{e.dates}</span>
              </div>
              <div>{e.degree}</div>
            </div>
          ))}
        </>
      ) : null,
    experience: (label) =>
      draft.experience.length ? (
        <>
          <div style={sectionStyle}>{label}</div>
          {draft.experience.map((job, i) => {
            const place = [job.company, job.location].filter(Boolean).join(" | ");
            const titleFirst = L.entry_layout === "title_first";
            return (
              <div key={i}>
                <div style={row}>
                  <span>{titleFirst ? job.title || place : place}</span>
                  <span style={{ fontWeight: 400, color: muted }}>{job.dates}</span>
                </div>
                {titleFirst ? (
                  <div style={{ color: hex(L.accent), fontWeight: 700, fontSize: pt(L.entry_title_size), marginBottom: 3 }}>{place}</div>
                ) : (
                  <div style={{ fontStyle: "italic", color: muted, fontSize: pt(L.entry_title_size), marginBottom: 3 }}>{job.title}</div>
                )}
                {bulletList(job.bullets.map((b) => ({ key: b._key, text: b.text })), L.job_space_after)}
              </div>
            );
          })}
        </>
      ) : null,
    skills: (label) => {
      if (!draft.skills?.length) return null;
      const grouped = (L.skills_layout === "grouped_inline" || L.skills_layout === "grouped_stacked") && skillGroups;
      return (
        <>
          <div style={sectionStyle}>{label}</div>
          {grouped ? (
            skillGroups.map((g) =>
              L.skills_layout === "grouped_inline" ? (
                <p key={g.label} style={{ margin: 0, marginBottom: 2 }}>
                  <b>{g.label}: </b>
                  {g.skills.join(", ")}
                </p>
              ) : (
                <div key={g.label} style={{ marginBottom: 4 }}>
                  <div style={{ fontWeight: 700 }}>{g.label}</div>
                  <p style={{ margin: 0 }}>{g.skills.join(", ")}</p>
                </div>
              ),
            )
          ) : (
            <p style={{ margin: 0 }}>{draft.skills.join(L.skills_layout === "pipe" ? " | " : ", ")}</p>
          )}
        </>
      );
    },
    certifications: (label) => extra("certifications", label),
    projects: (label) => extra("projects", label),
    awards: (label) => extra("awards", label),
    volunteer: (label) => extra("volunteer", label),
    publications: (label) => extra("publications", label),
    languages: (label) => extra("languages", label),
  };

  function extra(key: SectionKey, label: string): ReactNode {
    const items = (draft.extra_sections ?? []).find((s) => s.key === key)?.items.filter((i) => i.trim()) ?? [];
    if (!items.length) return null;
    return (
      <>
        <div style={sectionStyle}>{label}</div>
        {key === "languages" ? (
          <p style={{ margin: 0 }}>{items.join(", ")}</p>
        ) : (
          bulletList(items.map((text, i) => ({ key: i, text })), L.body_space_after + 2)
        )}
      </>
    );
  }

  return (
    <div ref={wrap} className="w-full">
      <div style={{ height: height * scale, width: PAGE_W * scale }} className="relative mx-auto">
        <div
          ref={inner}
          data-testid="resume-paper"
          style={{
            transform: `scale(${scale})`,
            transformOrigin: "top left",
            width: PAGE_W,
            minHeight: PAGE_H,
            padding: `${L.margin_tb * 96}px ${L.margin_lr * 96}px`,
            fontFamily: L.font_stack,
            fontSize: pt(L.body_size),
            lineHeight: 1.18,
            color: "#000",
            background: "#fff",
            backgroundImage:
              pages > 1
                ? `repeating-linear-gradient(to bottom, transparent 0, transparent ${PAGE_H - 1}px, #e4e4e7 ${PAGE_H - 1}px, #e4e4e7 ${PAGE_H}px)`
                : undefined,
          }}
          className="absolute left-0 top-0 rounded-sm shadow-paper"
        >
          <div
            style={{
              textAlign: L.name_align,
              fontSize: pt(L.name_size),
              fontWeight: 700,
              color: hex(L.ink),
              fontVariant: L.name_small_caps ? "small-caps" : "normal",
              lineHeight: 1.1,
            }}
          >
            {c.first_name} {c.last_name}
          </div>
          {draft.headline?.trim() && (
            <div style={{ textAlign: L.name_align, fontSize: pt(L.body_size + 1), fontWeight: 700, color: hex(L.accent), marginTop: 3 }}>{draft.headline}</div>
          )}
          <div
            style={{
              textAlign: L.name_align,
              fontSize: pt(L.contact_size),
              color: muted,
              marginTop: 3,
              marginBottom: pt(L.contact_space_after),
              ...(L.name_rule ? { borderBottom: `1px solid ${hex(L.rule_color ?? tint(L.ink, 0.72))}`, paddingBottom: 5 } : {}),
            }}
          >
            {contact}
          </div>

          {L.sections
            .filter((s) => s.visible)
            .map((s) => {
              const node = renderers[s.key]?.(s.label);
              return node ? <section key={s.key} data-section={s.key}>{node}</section> : null;
            })}
        </div>
      </div>
    </div>
  );
}
