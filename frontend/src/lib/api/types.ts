/**
 * Response shapes of the Job Taylor API. Request bodies that are Pydantic
 * models on the server are also generated into schema.d.ts
 * (`npm run gen:api`); the aliases at the bottom tie the two together so a
 * server-side model change surfaces here as a type error.
 */
import type { components } from "./schema";

type Schemas = components["schemas"];

export type TemplateKey =
  | "classic"
  | "modern"
  | "compact"
  | "executive"
  | "minimal"
  | "technical"
  | "early_career"
  | "traditional"
  | "hybrid";
export type SectionKey =
  | "summary"
  | "skills"
  | "experience"
  | "education"
  | "certifications"
  | "projects"
  | "awards"
  | "volunteer"
  | "publications"
  | "languages";
export type RuleStyle = "under" | "double" | "left_bar" | "band" | "none";
export type SkillsLayout = "comma" | "pipe" | "grouped_inline" | "grouped_stacked";
export type Density = "comfortable" | "standard" | "compact" | "tight";
export type PageTarget = "auto" | "1" | "2";
export type BulletLength = "auto" | "concise" | "standard" | "detailed";
export type SummaryLength = "short" | "standard";

/** What the user chose on top of a template (pipeline/render/templates.py StyleOptions). */
export interface StyleOptions {
  template: TemplateKey;
  ink: string | null;
  font: string | null;
  heading_rule: RuleStyle | null;
  density: Exclude<Density, "tight">;
  page_target: PageTarget | null;
  sections: { key: SectionKey; visible: boolean; label: string | null }[];
  skills_layout: SkillsLayout | null;
  bullets_per_role: BulletLength;
  summary_length: SummaryLength;
}

/** The exact look one document renders with: the template with every option applied. */
export interface ResolvedStyle {
  key: TemplateKey;
  label: string;
  font: string;
  font_stack: string;
  body_size: number;
  name_size: number;
  contact_size: number;
  section_size: number;
  entry_title_size: number;
  ink: string;
  accent: string;
  muted: string;
  rule_color: string | null;
  rule_size: number;
  rule_style: RuleStyle;
  name_rule: boolean;
  margin_tb: number;
  margin_lr: number;
  name_align: "center" | "left";
  name_small_caps: boolean;
  section_all_caps: boolean;
  section_small_caps: boolean;
  section_space_before: number;
  section_space_after: number;
  body_space_after: number;
  bullet_space_after: number;
  bullet_indent: number;
  job_space_after: number;
  contact_space_after: number;
  entry_layout: "company_first" | "title_first";
  skills_layout: SkillsLayout;
  page_target: PageTarget;
  density: Density;
  sections: { key: SectionKey; label: string; visible: boolean }[];
}

export interface DesignChoices {
  inks: { key: string; label: string; hex: string }[];
  fonts: { name: string; stack: string }[];
  sections: { key: SectionKey; labels: string[] }[];
  rule_styles: RuleStyle[];
  skills_layouts: SkillsLayout[];
  densities: Exclude<Density, "tight">[];
  page_targets: PageTarget[];
  bullet_lengths: BulletLength[];
  bullet_ranges: Record<Exclude<BulletLength, "auto">, string>;
  summary_lengths: SummaryLength[];
  min_contrast: number;
}

export interface ExtraSection {
  key: SectionKey;
  title: string;
  items: string[];
}
export type ProjectStatus = "draft" | "applied" | "interviewing" | "offer" | "rejected" | "archived";
export type JobStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";
export type Severity = "error" | "warning" | "info";

export interface TemplateInfo {
  key: TemplateKey;
  label: string;
  description: string;
  best_for?: string;
  spec?: ResolvedStyle;
}

export interface ApiKeyStatus {
  set: boolean;
  source: "app" | "env" | null;
  last4: string | null;
}

export interface SystemInfo {
  version: string;
  claude: { found: boolean; path: string | null; version: string | null; logged_in: boolean | null; method: string | null };
  api_key: ApiKeyStatus;
  sample_loaded: boolean;
  word: boolean;
  platform: string;
  data_root: string;
  inputs: { profile: string | null; resume: string | null; fact_bank: number | null; deny_patterns: number };
  onboarding_needed: boolean;
  templates: TemplateInfo[];
  design?: DesignChoices;
  statuses: ProjectStatus[];
  models: string[];
  efforts: string[];
  active_jobs: JobSummary[];
}

export interface DenyHit {
  where: string;
  pattern: string;
  text: string;
}

export interface JobSummary {
  id: string;
  kind: "generate" | "render" | "fact_bank" | "ingest" | "interview" | "job_search" | "job_search_suggest" | "job_search_discover";
  label: string;
  project_id: string | null;
  status: JobStatus;
  stage: string;
  stages_seen: string[];
  error: string | null;
  hint: string | null;
  deny: DenyHit[];
  created: string;
  elapsed: number | null;
  line_count: number;
  result: Record<string, unknown> | null;
}

export interface LastRun {
  kind: string;
  when: string;
  ok: boolean;
  model: string | null;
  effort: string | null;
  error: string | null;
}

export interface Project {
  id: string;
  /** The job search posting this project was started from, if any. */
  posting_id?: string;
  name: string;
  company: string;
  role: string;
  url: string;
  status: ProjectStatus;
  notes: string;
  applied_on: string | null;
  outcome_stage: number;
  outcome_dates: Record<string, string>;
  template: TemplateKey;
  style: Partial<StyleOptions>;
  resolved_style?: ResolvedStyle;
  cover_letter: boolean;
  created_at: string;
  updated_at: string;
  result_saved_at: string | null;
  rendered_at: string | null;
  last_generate: LastRun | null;
  last_render: LastRun | null;
  has_result: boolean;
  has_pdf: boolean;
  inputs_changed: string[];
  outputs_stale: boolean;
  active_job: JobSummary | null;
}

export interface Contact {
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  location: string;
  linkedin: string;
}

export interface Bullet {
  text: string;
  ids: string[];
}

export interface ExperienceEntry {
  company: string;
  location: string;
  dates: string;
  title: string;
  bullets: Bullet[];
}

export interface EducationEntry {
  institution: string;
  location: string;
  dates: string;
  degree: string;
}

/** One thing the posting asks for, against the candidate's evidence and this resume. */
export interface RequirementAudit {
  term: string;
  tier: string;
  status: "covered" | "positionable" | "adjacent" | "gap";
  kind: "hard" | "soft";
  in_output: boolean;
}

/** A grey-area skill the app proposes and only the candidate can approve. */
export interface SignOffAsk {
  term: string;
  skill: string;
  kind: "hard" | "soft";
  /** A detail is a short question about real work, answered with a number or a few words. */
  match: "detail" | "basic" | "close" | "ask";
  example?: string;
  because: string;
  employer: string;
  line: string;
}

/** A saved yes or no. */
export interface SignOff {
  n: number;
  term: string;
  skill: string;
  kind: "hard" | "soft" | "detail";
  status: "yes" | "no";
  line: string;
  employer: string;
}

export interface ResumeResult {
  schema: number;
  generated_at?: string;
  model?: string;
  effort?: string;
  template?: TemplateKey;
  inputs?: Record<string, string>;
  contact: Contact;
  /** The line under the name: what they are, then the specialties this posting ranks highest. */
  headline?: string;
  summary: string;
  education: EducationEntry[];
  experience: ExperienceEntry[];
  skills: string[];
  skill_groups?: { label: string; skills: string[] }[] | null;
  extra_sections?: ExtraSection[];
  style?: Partial<StyleOptions>;
  applied_density?: Density;
  cover_letter: Bullet[] | null;
  coverage?: { covered: string[]; missing: string[] };
  requirements?: RequirementAudit[];
  signoffs?: SignOffAsk[];
  page_count?: number | null;
  draft?: string;
  warnings?: string[];
  generation_warnings?: string[];
}

export interface FileInfo {
  name: string;
  size: number;
  modified: string;
}

export interface ProjectDetail {
  project: Project;
  job_text: string;
  result: ResumeResult | null;
  outputs: FileInfo[];
  job: JobSummary | null;
}

export interface Version {
  id: string;
  files: FileInfo[];
  template: TemplateKey | null;
  generated_at: string | null;
  page_count: number | null;
  summary: string;
  warnings: number;
}

export interface LintIssue {
  kind: string;
  severity: Severity;
  message: string;
  value?: string;
}

export interface LintResult {
  headline?: LintIssue[];
  summary: LintIssue[];
  bullets: Record<string, LintIssue[]>;
  skills: Record<string, LintIssue[]>;
  cover_letter: Record<string, LintIssue[]>;
  counts: Record<Severity, number>;
}

export interface FactInfo {
  text: string;
  employer: string;
  kind: string;
}

// Server-side Pydantic models (generated types). Fields filled by a
// default_factory are optional in the schema but always present in responses.
export type ProfileSection = Schemas["Section"] & { id: string };
export type Profile = Omit<Schemas["Profile"], "sections"> & { sections: ProfileSection[] };
export type ResumeStructure = Schemas["ResumeStructure"];
export type Fact = Schemas["Fact"];
export type Settings = Schemas["Settings"] & { model: string; effort: string };

export interface ProfilePayload {
  exists: boolean;
  file: string | null;
  updated: string | null;
  profile: Profile;
  backup?: string | null;
}

export interface ResumePayload {
  exists: boolean;
  file: string | null;
  updated: string | null;
  structure: ResumeStructure | null;
  originals: string[];
}

export interface UploadResult {
  upload_id: string;
  structure: ResumeStructure;
  needs_ai: boolean;
  prefill: {
    name: string;
    email: string;
    phone: string;
    location: string;
    linkedin: string;
    skills: string[];
  };
}

export interface FactsPayload {
  exists: boolean;
  facts: Fact[];
  companies: string[];
  kinds: string[];
  employer_issues: { id: string; employer: string }[];
}

export interface GuardrailsPayload {
  text: string;
  patterns: { line: number; pattern: string; error: string | null }[];
}

export interface TrashItem {
  id: string;
  name: string;
  company: string;
  deleted: string;
}
