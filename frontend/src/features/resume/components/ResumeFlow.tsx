/**
 * Upload, then structure (Claude steps in by itself when the layout can't be
 * read fully), then review, then confirm. Shared by the Base Resume page and
 * the onboarding wizard.
 */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Loader2, PenLine, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Callout } from "@/components/shared/Callout";
import { Button } from "@/components/ui/button";
import { useJobs } from "@/features/jobs/JobCenter";
import { api } from "@/lib/api/client";
import { keys, useSystem } from "@/lib/api/queries";
import type { JobSummary, ResumeStructure, UploadResult } from "@/lib/api/types";
import { ResumeDropzone } from "./ResumeDropzone";
import { cleanStructure, ReviewForm } from "./ReviewForm";

export type Prefill = UploadResult["prefill"];

const EMPTY: ResumeStructure = {
  summary: "",
  education: [],
  jobs: [{ company: "", location: "", dates: "", title: "", bullets: [""] }],
  other_sections: [],
  flags: [],
  source: "manual",
  source_file: "",
  raw_text: "",
  contact_lines: [],
  unread: [],
};

export function ResumeFlow({
  initial,
  initialUpload,
  onConfirmed,
  onCancel,
  confirmLabel = "Save as my base resume",
}: {
  initial?: ResumeStructure | null;
  initialUpload?: UploadResult | null;
  onConfirmed?: (prefill: Prefill | null) => void;
  onCancel?: () => void;
  confirmLabel?: string;
}) {
  const qc = useQueryClient();
  const { track } = useJobs();
  const { data: system } = useSystem();
  const claudeReady = !!system?.claude.found && system.claude.logged_in !== false;
  const [upload, setUpload] = useState<UploadResult | null>(initialUpload ?? null);
  const [structure, setStructure] = useState<ResumeStructure | null>(
    initial ?? (initialUpload && !initialUpload.needs_ai ? initialUpload.structure : null),
  );
  const [prefill, setPrefill] = useState<Prefill | null>(initialUpload?.prefill ?? null);
  const [aiRunning, setAiRunning] = useState(false);
  /** The upload Claude is reading for this form; a late answer never overwrites what was typed since. */
  const current = useRef("");

  const onUploaded = (r: UploadResult) => {
    setUpload(r);
    setPrefill(r.prefill);
    if (!r.needs_ai) {
      setStructure(r.structure);
      toast.success(`Found ${r.structure.jobs.length} role${r.structure.jobs.length === 1 ? "" : "s"}`, {
        description: "Review the details below, then save.",
      });
    } else {
      setStructure(null);
    }
  };

  /** What the deterministic reading did find, or an empty form. */
  const byHand = (u: UploadResult) => {
    current.current = "";
    setAiRunning(false);
    setStructure(u.structure.jobs.length ? u.structure : { ...EMPTY, source_file: u.structure.source_file });
  };

  const readWithClaude = async (upload: UploadResult) => {
    const mine = upload.upload_id;
    current.current = mine;
    setAiRunning(true);
    try {
      const job = await api.post<JobSummary>(`/api/resume/ai/${upload.upload_id}`);
      track(job, {
        title: "Reading your resume",
        open: false,
        successMessage: "Resume read. Review it before saving.",
        onSuccess: (j) => {
          if (current.current !== mine) return; // they went on by hand, or chose another file
          setAiRunning(false);
          const res = j.result as { structure: ResumeStructure; prefill: Prefill } | null;
          if (res) {
            setStructure(res.structure);
            setPrefill((p) => ({ ...res.prefill, ...Object.fromEntries(Object.entries(p ?? {}).filter(([, v]) => (Array.isArray(v) ? v.length : v))) }) as Prefill);
          }
        },
        onFailure: () => {
          if (current.current === mine) byHand(upload);
        },
      });
    } catch (e) {
      setAiRunning(false);
      toast.error((e as Error).message);
    }
  };

  // An unusual layout goes to Claude without asking, once per upload.
  const sent = useRef("");
  useEffect(() => {
    if (!upload?.needs_ai || structure || !claudeReady || sent.current === upload.upload_id) return;
    sent.current = upload.upload_id;
    void readWithClaude(upload);
  });

  const confirm = useMutation({
    mutationFn: (s: ResumeStructure) =>
      api.post<{ file: string; fact_bank_issues: { id: string; employer: string }[] }>("/api/resume/confirm", {
        structure: cleanStructure(s),
        upload_id: upload?.upload_id,
      }),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: keys.resume });
      qc.invalidateQueries({ queryKey: keys.system });
      qc.invalidateQueries({ queryKey: keys.facts });
      qc.invalidateQueries({ queryKey: keys.projects });
      toast.success("Base resume saved", { description: r.file });
      if (r.fact_bank_issues.length)
        toast.warning(`${r.fact_bank_issues.length} fact(s) in your fact bank name an employer that's no longer on your resume`, {
          description: "Update them under Evidence so they stay citable.",
          duration: 10_000,
        });
      onConfirmed?.(prefill);
    },
    onError: (e) => toast.error("Couldn't save", { description: (e as Error).message }),
  });

  if (!structure) {
    return (
      <div className="grid gap-4">
        {upload?.needs_ai ? (
          <Callout
            tone={aiRunning ? "info" : "warning"}
            title={aiRunning ? "This layout is unusual, so Claude is reading it" : "We couldn't read every job in this layout"}
            action={
              <div className="flex gap-2">
                <Button size="sm" variant="outline" onClick={() => byHand(upload)}>
                  <PenLine /> Fill in by hand
                </Button>
                {!aiRunning && (
                  <Button size="sm" onClick={() => readWithClaude(upload)}>
                    <Sparkles /> Read it with Claude
                  </Button>
                )}
              </div>
            }
          >
            {aiRunning && <Loader2 className="mr-1.5 inline size-3.5 animate-spin" aria-hidden />}
            Employers, titles, dates, and bullets are copied word for word, then checked against your file. It usually takes under a
            minute.
          </Callout>
        ) : null}
        {!aiRunning && <ResumeDropzone onUploaded={onUploaded} />}
        {onCancel && (
          <div>
            <Button variant="ghost" onClick={onCancel}>
              Cancel
            </Button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="grid gap-5">
      {structure.source_file && (
        <p className="text-xs text-muted-foreground">
          From <span className="font-medium text-foreground">{structure.source_file.replace(/^\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2}_/, "")}</span>
          {structure.source === "ai" ? ", structured by Claude" : structure.source === "heuristic" ? ", read automatically" : ""}.
        </p>
      )}
      {!!structure.unread.length && (
        <Callout tone="warning" title={`${structure.unread.length} line${structure.unread.length === 1 ? "" : "s"} couldn't be placed. Add anything that matters below.`}>
          <ul className="mt-1 grid max-h-40 gap-0.5 overflow-y-auto">
            {structure.unread.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
        </Callout>
      )}
      <ReviewForm value={structure} onChange={setStructure} />
      <div className="sticky bottom-4 z-20 flex flex-wrap items-center justify-end gap-2 rounded-xl border bg-popover/95 px-4 py-3 shadow-lift backdrop-blur">
        <span className="mr-auto text-xs text-muted-foreground">
          {structure.flags.length ? `${structure.flags.length} flagged field(s) left to check` : "Everything checks out"}
        </span>
        <Button
          variant="ghost"
          onClick={() => {
            setStructure(initial ?? null);
            setUpload(null);
            onCancel?.();
          }}
        >
          Cancel
        </Button>
        <Button loading={confirm.isPending} onClick={() => confirm.mutate(structure)}>
          <Check /> {confirmLabel}
        </Button>
      </div>
    </div>
  );
}
