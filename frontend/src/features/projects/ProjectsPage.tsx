import { AnimatePresence, motion } from "framer-motion";
import { Briefcase, Inbox, Plus, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState } from "@/components/shared/EmptyState";
import { PageHeader } from "@/components/shared/PageHeader";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { ProjectCard } from "./components/ProjectCard";
import { SetupCard } from "./components/SetupCard";
import { TrashSection } from "./components/TrashSection";
import { useReadiness } from "@/features/job-search/api";
import { useProjects, useSystem } from "@/lib/api/queries";
import type { ProjectStatus } from "@/lib/api/types";
import { ROUTES } from "@/lib/routes";
import { cn } from "@/lib/utils";

type Filter = "all" | "active" | ProjectStatus;
type Sort = "updated" | "created" | "company";

const FILTERS: { key: Filter; label: string }[] = [
  { key: "all", label: "All" },
  { key: "active", label: "In progress" },
  { key: "draft", label: "Drafts" },
  { key: "applied", label: "Applied" },
  { key: "interviewing", label: "Interviewing" },
  { key: "offer", label: "Offers" },
  { key: "rejected", label: "Closed" },
  { key: "archived", label: "Archived" },
];

export function ProjectsPage() {
  const { data: projects, isLoading: projectsLoading, isError } = useProjects();
  const { data: system, isLoading: systemLoading } = useSystem();
  const { data: readiness } = useReadiness();
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<Sort>("updated");

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    for (const p of projects ?? []) c[p.status] = (c[p.status] ?? 0) + 1;
    return c;
  }, [projects]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = (projects ?? []).filter((p) => {
      if (filter === "active" && !["draft", "applied", "interviewing"].includes(p.status)) return false;
      if (filter !== "all" && filter !== "active" && p.status !== filter) return false;
      if (filter === "all" && p.status === "archived") return false;
      return !q || `${p.name} ${p.company} ${p.role} ${p.notes}`.toLowerCase().includes(q);
    });
    return [...list].sort((a, b) =>
      sort === "company"
        ? (a.company || a.name).localeCompare(b.company || b.name)
        : sort === "created"
          ? b.created_at.localeCompare(a.created_at)
          : b.updated_at.localeCompare(a.updated_at),
    );
  }, [projects, filter, query, sort]);

  // /api/system asks the Claude CLI who is signed in, which can take seconds; readiness knows the files right away.
  const has = system
    ? { profile: !!system.inputs.profile, resume: !!system.inputs.resume }
    : readiness && { profile: readiness.has_profile, resume: readiness.has_resume };
  const needsSetup = !!has && !(has.profile && has.resume);
  const empty = projects?.length === 0;
  // An empty home offers one thing, so wait to know whether that is setup or a first project.
  const isLoading = projectsLoading || (empty && !has && systemLoading);
  // Archived projects are hidden from "All", so the filters stay reachable even for one of them.
  const showTools = !empty && ((projects?.length ?? 0) > 1 || !!counts.archived || filter !== "all" || !!query);

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
      <PageHeader
        title="Projects"
        description="One project per job posting. Each keeps its tailored resume, every earlier version, and where you are in the process."
        actions={
          !empty && (
            <Button asChild variant="gradient">
              <Link to={ROUTES.newProject}>
                <Plus /> New project
              </Link>
            </Button>
          )
        }
      />

      {needsSetup && <SetupCard resume={has.resume} />}

      {showTools && (
        <div className="mt-6 flex flex-col gap-3 lg:flex-row lg:items-center">
          <div className="-mx-1 flex gap-1 overflow-x-auto px-1 pb-1 lg:pb-0">
            {FILTERS.map((f) => {
              const n = f.key === "all" ? (projects?.length ?? 0) - (counts.archived ?? 0) : f.key === "active" ? (counts.draft ?? 0) + (counts.applied ?? 0) + (counts.interviewing ?? 0) : (counts[f.key] ?? 0);
              if (f.key !== "all" && f.key !== filter && !n) return null;
              return (
                <button
                  key={f.key}
                  type="button"
                  onClick={() => setFilter(f.key)}
                  className={cn(
                    "flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1 text-[13px] font-medium transition-colors",
                    filter === f.key
                      ? "border-foreground/15 bg-foreground text-background"
                      : "bg-background text-muted-foreground hover:bg-secondary hover:text-foreground",
                  )}
                >
                  {f.label}
                  <span className={cn("tabular-nums", filter === f.key ? "text-background/70" : "text-muted-foreground/70")}>{n}</span>
                </button>
              );
            })}
          </div>
          <div className="flex gap-2 lg:ml-auto">
            <div className="relative flex-1 lg:w-44 lg:flex-none">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" />
              <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Filter projects" className="pl-8" aria-label="Filter projects" />
            </div>
            <Select
              aria-label="Sort"
              value={sort}
              onValueChange={(v) => setSort(v as Sort)}
              className="w-40"
              options={[
                { value: "updated", label: "Recently updated" },
                { value: "created", label: "Newest first" },
                { value: "company", label: "Company A to Z" },
              ]}
            />
          </div>
        </div>
      )}

      <div className="mt-6">
        {isLoading ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-[168px] rounded-xl" />
            ))}
          </div>
        ) : isError && !projects ? (
          <EmptyState icon={Inbox} title="Your projects didn't load" description="They are still saved on this computer. Check that Job Taylor is running, then refresh this page." />
        ) : empty ? (
          !needsSetup && (
            <EmptyState
              icon={Briefcase}
              title="Tailor a resume to a job"
              description="Paste a job posting and Job Taylor writes a resume for it from your real experience."
              action={
                <Button asChild variant="gradient">
                  <Link to={ROUTES.newProject}>Paste a posting</Link>
                </Button>
              }
            />
          )
        ) : !visible.length ? (
          <EmptyState icon={Inbox} title="No matching projects" description="Try a different filter or search." />
        ) : (
          <motion.div layout className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <AnimatePresence initial={false}>
              {visible.map((p) => (
                <ProjectCard key={p.id} project={p} />
              ))}
            </AnimatePresence>
          </motion.div>
        )}
      </div>

      <TrashSection />
    </div>
  );
}
