import { useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Copy, Loader2, MoreHorizontal, Trash2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Monogram } from "@/components/shared/Monogram";
import { StatusBadge } from "@/components/shared/status";
import { AlertDialog, AlertDialogContent } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuRadioGroup, DropdownMenuRadioItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Tooltip } from "@/components/ui/tooltip";
import { api } from "@/lib/api/client";
import { keys } from "@/lib/api/queries";
import type { Project } from "@/lib/api/types";
import { ROUTES } from "@/lib/routes";
import { cn } from "@/lib/utils";
import { cardLine, currentStage, STAGES } from "../cardStatus";

const INPUT_NAMES: Record<string, string> = { profile: "profile", resume: "base resume", fact_bank: "evidence" };
const LIST = new Intl.ListFormat("en");

export function ProjectCard({ project: p }: { project: Project }) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const refresh = () => qc.invalidateQueries({ queryKey: keys.projects });

  const setStage = useMutation({
    mutationFn: (key: string) => api.patch(`/api/projects/${p.id}`, STAGES.find((s) => s.key === key)!.patch),
    onSuccess: refresh,
    onError: (e) => toast.error((e as Error).message),
  });
  const duplicate = useMutation({
    mutationFn: () => api.post<Project>(`/api/projects/${p.id}/duplicate`),
    onSuccess: (copy) => {
      refresh();
      toast.success("Project duplicated", { action: { label: "Open", onClick: () => navigate(ROUTES.project(copy.id)) } });
    },
    onError: (e) => toast.error((e as Error).message),
  });
  const remove = useMutation({
    mutationFn: () => api.del<{ trash_id: string }>(`/api/projects/${p.id}`),
    onSuccess: ({ trash_id }) => {
      refresh();
      qc.invalidateQueries({ queryKey: keys.trash });
      toast("Moved to trash", {
        description: p.name,
        action: {
          label: "Undo",
          onClick: () =>
            api.post(`/api/trash/${trash_id}/restore`).then(() => {
              refresh();
              qc.invalidateQueries({ queryKey: keys.trash });
            }),
        },
      });
    },
    onError: (e) => toast.error((e as Error).message),
  });

  const line = cardLine(p);
  // Once it is sent, a resume that predates an edit is history, not something to fix.
  const outdated = p.status === "draft" && p.has_result && !p.active_job && p.inputs_changed.length > 0;
  return (
    <motion.div layout initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.98 }}>
      <Card
        role="link"
        tabIndex={0}
        onClick={() => navigate(ROUTES.project(p.id))}
        onKeyDown={(e) => e.key === "Enter" && e.target === e.currentTarget && navigate(ROUTES.project(p.id))}
        className="group flex h-full cursor-pointer flex-col p-4 transition-all hover:-translate-y-0.5 hover:border-foreground/15 hover:shadow-lift focus-visible:ring-2 focus-visible:ring-ring"
      >
        <div className="flex items-start gap-3">
          <Monogram text={p.company || p.name} />
          <div className="min-w-0 flex-1">
            <div className="truncate text-[15px] font-semibold leading-tight tracking-tight">{p.role || p.name}</div>
            <div className="mt-0.5 truncate text-sm text-muted-foreground">{p.company || "Company not set"}</div>
          </div>
          <div onClick={(e) => e.stopPropagation()}>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" size="icon-sm" className="-mr-1.5 -mt-1 opacity-60 group-hover:opacity-100" aria-label="Project actions">
                  <MoreHorizontal />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuLabel>Where it stands</DropdownMenuLabel>
                <DropdownMenuRadioGroup value={currentStage(p)} onValueChange={(v) => setStage.mutate(v)}>
                  {STAGES.map((s) => (
                    <DropdownMenuRadioItem key={s.key} value={s.key}>
                      <span className={cn("size-2 rounded-full", s.dot)} />
                      {s.label}
                    </DropdownMenuRadioItem>
                  ))}
                </DropdownMenuRadioGroup>
                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => duplicate.mutate()}>
                  <Copy /> Duplicate
                </DropdownMenuItem>
                <DropdownMenuItem destructive onSelect={() => setConfirmDelete(true)}>
                  <Trash2 /> Move to trash
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-1.5">
          <StatusBadge status={p.status} />
          {p.cover_letter && <Badge variant="outline">Cover letter</Badge>}
          {outdated && (
            <Tooltip content={`Your ${LIST.format(p.inputs_changed.map((k) => INPUT_NAMES[k] ?? k))} changed after this resume was made. Create it again to use the latest.`}>
              <span className="flex">
                <Badge variant="warning">Your details changed</Badge>
              </span>
            </Tooltip>
          )}
        </div>

        <div className="mt-4 border-t pt-3 text-xs text-muted-foreground">
          <span className={cn("flex items-center gap-1.5", line.tone === "busy" && "font-medium text-primary", line.tone === "problem" && "text-destructive")}>
            {line.tone === "busy" && <Loader2 className="size-3.5 animate-spin" />}
            {line.text}
          </span>
        </div>
      </Card>
      <AlertDialog open={confirmDelete} onOpenChange={setConfirmDelete}>
        <AlertDialogContent
          title="Move this project to the trash?"
          description={`"${p.name}" and its resume versions move to the trash. You can restore it from the bottom of this page.`}
          confirmLabel="Move to trash"
          destructive
          onConfirm={() => remove.mutate()}
        />
      </AlertDialog>
    </motion.div>
  );
}
