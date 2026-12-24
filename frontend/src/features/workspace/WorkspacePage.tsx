import { CircleAlert, Eye, FileText, Gauge, History, LayoutTemplate, NotebookPen, PenLine, ArrowLeft } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { EmptyState } from "@/components/shared/EmptyState";
import { AlertDialog, AlertDialogContent } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { InterviewSheet } from "@/features/interview/InterviewSheet";
import { openAsks } from "@/features/signoff/signoff";
import { SignOffPanel } from "@/features/signoff/SignOffPanel";
import { useJobs, useJobState } from "@/features/jobs/JobCenter";
import { ContentEditor } from "./components/ContentEditor";
import { HistoryPanel } from "./components/HistoryPanel";
import { InsightsPanel } from "./components/InsightsPanel";
import { NextStep } from "./components/NextStep";
import { PostingPanel } from "./components/PostingPanel";
import { PreviewPane } from "./components/PreviewPane";
import { ReadyCard } from "./components/ReadyCard";
import { StatusBanners } from "./components/StatusBanners";
import { DesignTab } from "./components/DesignTab";
import { TrackingPanel } from "./components/TrackingPanel";
import { WorkspaceHeader } from "./components/WorkspaceHeader";
import { WorkspaceSkeleton } from "./components/WorkspaceSkeleton";
import { resumeFile } from "./files";
import { useProjectActions } from "./hooks/useProjectActions";
import { useWorkspaceDraft } from "./hooks/useWorkspaceDraft";
import { api, projectFileUrl } from "@/lib/api/client";
import { usePatchProject, useProject, useProjectFacts, useSignOffs, useSystem } from "@/lib/api/queries";
import { isDone } from "@/lib/api/sse";
import type { FileInfo, JobSummary, ProjectDetail } from "@/lib/api/types";
import { ROUTES } from "@/lib/routes";

/** One job application: edit the tailored resume beside its rendered PDF. */
export default function WorkspacePage() {
  const { id = "" } = useParams();
  const { data, isLoading, error } = useProject(id);

  if (isLoading) return <WorkspaceSkeleton />;
  if (error || !data)
    return (
      <div className="mx-auto max-w-2xl p-6 pt-16">
        <EmptyState
          icon={CircleAlert}
          title="Project not found"
          description={(error as Error)?.message ?? "It may have been moved to the trash."}
          action={
            <Button asChild>
              <Link to={ROUTES.projects}>Back to projects</Link>
            </Button>
          }
        />
      </div>
    );
  return <Workspace key={id} detail={data} />;
}

function Workspace({ detail }: { detail: ProjectDetail }) {
  const { project, result, outputs } = detail;
  const pid = project.id;
  const { open: openJob } = useJobs();
  const { data: system } = useSystem();
  const { data: facts } = useProjectFacts(pid);
  const { data: signOffs } = useSignOffs();

  const { draft, update, save, saveState, lint, resetSaved } = useWorkspaceDraft(detail);
  const { startJob, duplicate, remove, restoreVersion } = useProjectActions(project, resetSaved);
  const patch = usePatchProject(pid);
  const [tab, setTab] = useState("content");
  const [confirmRegen, setConfirmRegen] = useState(false);
  const [interviewOpen, setInterviewOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  // Latest job for this project (live if it's running).
  const jobState = useJobState(detail.job?.id);
  const job: JobSummary | null = jobState?.job ?? detail.job ?? null;
  const running = !!job && !isDone(job);

  const showFlagged = useCallback(() => {
    setTab("content");
    window.setTimeout(() => {
      const first = document.querySelector<HTMLElement>("[data-flagged]");
      first?.scrollIntoView({ block: "center", behavior: "smooth" });
      first?.focus({ preventScroll: true }); // opens the explanation
    }, 50);
  }, []);

  const render = useCallback(
    async () => {
      if (!draft) return;
      if (lint?.counts.error) {
        toast.error("Fix the lines marked in red first", { description: "They match your never-claim list or cite work that isn't yours." });
        showFlagged();
        return;
      }
      if (!(await save(draft))) return;
      startJob.mutate({ kind: "render" });
    },
    [draft, lint, save, startJob, showFlagged],
  );

  // Download always means the resume as it reads now: edits go into the files first.
  const [downloading, setDownloading] = useState(false);
  const download = async (pick = resumeFile) => {
    const fetchFile = (files: FileInfo[]) => {
      const file = pick(files);
      if (!file) return toast.error("That file isn't there yet", { description: "Open Last run details to see why." });
      const a = document.createElement("a");
      a.href = projectFileUrl(pid, file.name, { download: true });
      a.download = file.name;
      a.click();
      if (pick === resumeFile && !file.name.endsWith(".pdf")) {
        toast("Downloaded the Word file", { description: "No PDF could be made this time. Open Last run details to see why." });
      }
    };
    if (!stale && pick(outputs)) return fetchFile(outputs);
    if (!draft || lint?.counts.error) return render();
    setDownloading(true);
    if (!(await save(draft))) return setDownloading(false);
    startJob.mutate(
      {
        kind: "render",
        quiet: true,
        onFail: () => setDownloading(false),
        onDone: () =>
          api
            .get<ProjectDetail>(`/api/projects/${pid}`)
            .then((d) => fetchFile(d.outputs))
            .catch((e) => toast.error((e as Error).message))
            .finally(() => setDownloading(false)),
      },
      { onError: () => setDownloading(false) },
    );
  };

  // Ctrl/Cmd+S: save now and re-render.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "s" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        if (!running && draft) render();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [render, running, draft]);

  const pdf = outputs.find((f) => f.name.startsWith("out_resume_") && f.name.endsWith(".pdf"));
  const pdfUrl = pdf ? projectFileUrl(pid, pdf.name, { bust: project.rendered_at ?? pdf.modified }) : null;
  const stale = saveState !== "saved" || project.outputs_stale;
  const blockedInputs = system?.onboarding_needed;
  const generate = () => startJob.mutate({ kind: "generate" });

  const preview = <PreviewPane project={project} result={result} draft={draft} pdfUrl={pdfUrl} stale={stale} wordAvailable={system?.word} />;

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6">
      <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2 text-muted-foreground">
        <Link to={ROUTES.projects}>
          <ArrowLeft /> Projects
        </Link>
      </Button>

      <WorkspaceHeader
        project={project}
        outputs={outputs}
        job={job}
        hasDraft={!!draft}
        saveState={saveState}
        running={running}
        downloading={downloading}
        blockedInputs={blockedInputs}
        generating={startJob.isPending && startJob.variables?.kind === "generate"}
        onDownload={download}
        onGenerate={() => (draft ? setConfirmRegen(true) : generate())}
        onInterview={() => setInterviewOpen(true)}
        onDuplicate={() => duplicate.mutate()}
        onDelete={() => setConfirmDelete(true)}
        onOpenJob={openJob}
      />

      <StatusBanners
        project={project}
        job={job}
        running={running}
        hasDraft={!!draft}
        blockedInputs={blockedInputs}
        onOpenJob={openJob}
        onRegenerate={() => setConfirmRegen(true)}
      />

      {draft && result && !running && (
        <SignOffPanel
          result={result}
          onApproved={async () => {
            if (!(await save(draft))) return;
            generate();
          }}
        />
      )}

      {draft && !running && (
        <NextStep
          project={project}
          lint={lint}
          openQuestions={openAsks(result?.signoffs, signOffs?.items).length}
          applying={patch.isPending}
          onReview={showFlagged}
          onApplied={() =>
            patch.mutate({ outcome_stage: 1 }, { onSuccess: () => toast.success("Marked as applied. Good luck!"), onError: (e) => toast.error((e as Error).message) })
          }
        />
      )}

      <Tabs value={tab} onValueChange={setTab} className="mt-6">
        <div className="-mx-1 overflow-x-auto px-1 pb-1">
          <TabsList>
            <TabsTrigger value="content">
              <PenLine /> Content
              {!!lint?.counts.error && <span className="ml-0.5 size-1.5 rounded-full bg-destructive" />}
            </TabsTrigger>
            <TabsTrigger value="preview" className="lg:hidden">
              <Eye /> Preview
            </TabsTrigger>
            <TabsTrigger value="template">
              <LayoutTemplate /> Design
            </TabsTrigger>
            <TabsTrigger value="insights" disabled={!draft}>
              <Gauge /> Insights
            </TabsTrigger>
            <TabsTrigger value="posting">
              <FileText /> Posting
            </TabsTrigger>
            <TabsTrigger value="history">
              <History /> History
            </TabsTrigger>
            <TabsTrigger value="tracking">
              <NotebookPen /> Tracking
            </TabsTrigger>
          </TabsList>
        </div>

        <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(380px,44%)] 2xl:grid-cols-[minmax(0,1fr)_600px]">
          <div className="min-w-0">
            <TabsContent value="content" className="mt-0">
              {draft ? (
                <ContentEditor draft={draft} update={update} lint={lint} facts={facts} />
              ) : (
                <ReadyCard project={project} running={running} disabled={blockedInputs} onGenerate={generate} />
              )}
            </TabsContent>
            <TabsContent value="preview" className="mt-0 lg:hidden">
              {preview}
            </TabsContent>
            <TabsContent value="template" className="mt-0">
              <DesignTab
                project={project}
                result={result}
                canRender={!!draft}
                running={running}
                onRender={render}
                onRegenerate={() => setConfirmRegen(true)}
              />
            </TabsContent>
            <TabsContent value="insights" className="mt-0">
              {result && <InsightsPanel pid={pid} result={result} lint={lint} />}
            </TabsContent>
            <TabsContent value="posting" className="mt-0">
              <PostingPanel project={project} jobText={detail.job_text} result={result} />
            </TabsContent>
            <TabsContent value="history" className="mt-0">
              {result ? (
                <HistoryPanel pid={pid} current={result} onRestore={(vid) => restoreVersion.mutate(vid)} />
              ) : (
                <EmptyState icon={History} title="No versions yet" description="Generate a resume to start its history." />
              )}
            </TabsContent>
            <TabsContent value="tracking" className="mt-0">
              <TrackingPanel project={project} />
            </TabsContent>
          </div>
          <aside className="hidden lg:block">
            <div className="sticky top-20">{preview}</div>
          </aside>
        </div>
      </Tabs>

      <AlertDialog open={confirmRegen} onOpenChange={setConfirmRegen}>
        <AlertDialogContent
          title="Generate a fresh draft?"
          description="Claude re-tailors your materials to this posting. The current version, including any hand edits, is kept in History, and you can restore it anytime."
          confirmLabel="Regenerate"
          onConfirm={async () => {
            if (draft && !(await save(draft))) return;
            generate();
          }}
        />
      </AlertDialog>
      <InterviewSheet
        projectId={pid}
        open={interviewOpen}
        onOpenChange={setInterviewOpen}
        onDone={async () => {
          setInterviewOpen(false);
          if (draft && !(await save(draft))) return;
          generate();
        }}
      />
      <AlertDialog open={confirmDelete} onOpenChange={setConfirmDelete}>
        <AlertDialogContent
          title="Move this project to the trash?"
          description="You can restore it from the Projects page."
          confirmLabel="Move to trash"
          destructive
          onConfirm={() => remove.mutate()}
        />
      </AlertDialog>
    </div>
  );
}
