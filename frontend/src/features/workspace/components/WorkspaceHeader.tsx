import { ChevronDown, Copy, FileText, FolderOpen, MessageSquareQuote, MoreHorizontal, RefreshCcw, Sparkles, Trash2 } from "lucide-react";
import type { ComponentProps } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Monogram } from "@/components/shared/Monogram";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { api } from "@/lib/api/client";
import { usePatchProject } from "@/lib/api/queries";
import type { FileInfo, JobSummary, Project } from "@/lib/api/types";
import { ROUTES } from "@/lib/routes";
import { formatDate, relativeTime } from "@/lib/utils";
import { DownloadMenu } from "./DownloadMenu";
import { EditableTitle } from "./EditableTitle";
import { SaveIndicator, type SaveState } from "./SaveIndicator";
import { StatusMenu } from "./StatusMenu";

/** Title, status and the primary actions (download, improve, more) for one project. */
export function WorkspaceHeader({
  project,
  outputs,
  job,
  hasDraft,
  saveState,
  running,
  downloading,
  blockedInputs,
  generating,
  onDownload,
  onGenerate,
  onInterview,
  onDuplicate,
  onDelete,
  onOpenJob,
}: {
  project: Project;
  outputs: FileInfo[];
  job: JobSummary | null;
  hasDraft: boolean;
  saveState: SaveState;
  running: boolean;
  downloading: boolean;
  blockedInputs: boolean | undefined;
  generating: boolean;
  onDownload: ComponentProps<typeof DownloadMenu>["onDownload"];
  onGenerate: () => void;
  onInterview: () => void;
  onDuplicate: () => void;
  onDelete: () => void;
  onOpenJob: (jobId: string) => void;
}) {
  const patch = usePatchProject(project.id);
  const onError = (e: unknown) => toast.error((e as Error).message);

  return (
    <div className="flex flex-col gap-4 xl:flex-row xl:items-center">
      <div className="flex min-w-0 flex-1 items-center gap-3.5">
        <Monogram text={project.company || project.name} className="size-12 text-base" />
        <div className="min-w-0">
          <EditableTitle value={project.name} onSave={(name) => patch.mutate({ name }, { onError })} />
          <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-muted-foreground">
            <StatusMenu project={project} onChange={(status) => patch.mutate({ status })} />
            {project.company && !project.name.includes(project.company) && <span>{project.company}</span>}
            {project.posting_id && (
              <Link to={ROUTES.jobSearchPipeline} className="rounded-full border px-2 py-0.5 text-[11px] font-medium hover:bg-secondary">
                From job search
              </Link>
            )}
            <span className="hidden sm:inline">·</span>
            <span>{project.last_generate?.ok ? `Written ${relativeTime(project.last_generate.when)}` : `Added ${formatDate(project.created_at)}`}</span>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {hasDraft && <SaveIndicator state={saveState} />}
        {hasDraft ? (
          <>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" disabled={running || blockedInputs} loading={generating}>
                  {!generating && <Sparkles />} Improve <ChevronDown className="!size-3.5 opacity-60" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-72">
                <DropdownMenuItem onSelect={onInterview} className="items-start">
                  <MessageSquareQuote className="mt-0.5" />
                  <span>
                    <span className="block font-medium">Experience Check-In</span>
                    <span className="block text-xs text-muted-foreground">Answer a few questions, then get a stronger draft</span>
                  </span>
                </DropdownMenuItem>
                <DropdownMenuItem onSelect={onGenerate} className="items-start">
                  <RefreshCcw className="mt-0.5" />
                  <span>
                    <span className="block font-medium">Write a fresh draft</span>
                    <span className="block text-xs text-muted-foreground">Same materials. This version stays in History</span>
                  </span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
            <DownloadMenu outputs={outputs} disabled={running && !downloading} loading={downloading} onDownload={onDownload} />
          </>
        ) : (
          <Button variant="gradient" onClick={onGenerate} disabled={running || blockedInputs} loading={generating}>
            {!generating && <Sparkles />} Create my resume
          </Button>
        )}
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="More actions">
              <MoreHorizontal />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={onDuplicate}>
              <Copy /> Duplicate for a similar role
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={() => api.post(`/api/projects/${project.id}/open-folder`).catch(onError)}>
              <FolderOpen /> Open project folder
            </DropdownMenuItem>
            {job && (
              <DropdownMenuItem onSelect={() => onOpenJob(job.id)}>
                <FileText /> Last run details
              </DropdownMenuItem>
            )}
            <DropdownMenuSeparator />
            <DropdownMenuItem destructive onSelect={onDelete}>
              <Trash2 /> Move to trash
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </div>
  );
}
