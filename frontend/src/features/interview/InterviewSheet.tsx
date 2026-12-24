import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, MessageSquareQuote, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { Callout } from "@/components/shared/Callout";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useJobState, useJobs } from "@/features/jobs/JobCenter";
import { api } from "@/lib/api/client";
import { keys } from "@/lib/api/queries";
import type { JobSummary } from "@/lib/api/types";
import { startingAnswers, type Answers } from "@/features/signoff/signoff";
import { SignOffList } from "@/features/signoff/SignOffList";
import { useSaveSignOffs } from "@/features/signoff/useSaveSignOffs";
import { buildPayload, describePayload, emptyDraft, hasContent, type InterviewData, type InterviewDraft } from "./interview";

/**
 * An optional, short interview before generating: a few questions about this posting plus the
 * skills worth confirming. Answers are saved to the fact bank and profile, so later applications
 * reuse them, then `onDone` starts the generation.
 */
export function InterviewSheet({
  projectId,
  open,
  onOpenChange,
  onDone,
}: {
  projectId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Called after answers are saved (or the interview is skipped). The parent closes the sheet and starts the generation. */
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const { track } = useJobs();
  const [jobId, setJobId] = useState<string | null>(null);
  const [draft, setDraft] = useState<InterviewDraft>(emptyDraft);
  const [changed, setChanged] = useState<Answers | null>(null);
  const saveSignOffs = useSaveSignOffs();
  const [startError, setStartError] = useState<string | null>(null);
  const started = useRef(false);
  const showing = useRef(open);
  useEffect(() => {
    showing.current = open;
    return () => {
      showing.current = false;
    };
  }, [open]);
  const stream = useJobState(jobId);

  // Prepare fresh questions each time the sheet opens, since the posting may have changed.
  useEffect(() => {
    if (!open) {
      started.current = false;
      setJobId(null);
      setDraft(emptyDraft());
      setChanged(null);
      setStartError(null);
      return;
    }
    if (started.current) return;
    started.current = true;
    api
      .post<JobSummary>(`/api/projects/${projectId}/interview/questions`)
      .then((job) => {
        setJobId(job.id);
        track(job, { open: false, successMessage: () => (showing.current ? null : "Your questions are ready") });
      })
      .catch((e: Error) => setStartError(e.message));
  }, [open, projectId, track]);

  const job = stream?.job ?? null;
  const data = job?.status === "succeeded" ? ((job.result as unknown as InterviewData | null) ?? null) : null;
  const failed = !!startError || job?.status === "failed" || job?.status === "cancelled";
  const asks = data?.signoffs ?? [];
  const decisions = changed ?? startingAnswers(asks);
  const payload = data ? buildPayload(data, draft, decisions) : null;

  const save = useMutation({
    mutationFn: async () => {
      await saveSignOffs(asks, decisions);
      return api.post<{ facts_added: number }>(`/api/projects/${projectId}/interview/answers`, { answers: payload?.answers ?? [] });
    },
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: keys.facts });
      qc.invalidateQueries({ queryKey: keys.projects });
      if (r.facts_added) toast.success("Your answers are saved for future applications");
      onDone();
    },
    onError: (e) => toast.error((e as Error).message),
  });

  const skip = () => onDone();

  const setAnswer = (id: string, patch: Partial<{ text: string; employer: string }>) =>
    setDraft((d) => {
      const cur = d.answers[id] ?? { text: "", employer: "general" };
      return { ...d, answers: { ...d.answers, [id]: { ...cur, ...patch } } };
    });

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="sm:max-w-2xl" aria-describedby={undefined}>
        <div className="border-b px-6 py-5">
          <h2 className="flex items-center gap-2 text-lg font-semibold tracking-tight">
            <MessageSquareQuote className="size-5 text-primary" /> Experience Check-In
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Short answers are fine, and you can skip anything. What you share is saved, so your next applications use it too.
          </p>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          {!data && !failed && (
            <div className="flex items-center gap-3 rounded-lg border px-4 py-6 text-sm text-muted-foreground" role="status">
              <Loader2 className="size-4 animate-spin" /> Reading the posting and your materials to write your questions...
            </div>
          )}

          {failed && (
            <Callout tone="warning" title="Couldn't prepare questions">
              {startError ?? job?.hint ?? job?.error ?? "Something went wrong."} You can still generate without the check-in.
            </Callout>
          )}

          {data && (
            <>
              {asks.length > 0 && <SignOffList asks={asks} answers={decisions} companies={data.companies} onChange={setChanged} />}

              {data.questions.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold">If you have another minute</h3>
                  <p className="mt-0.5 text-sm text-muted-foreground">One real example is worth more than any skill. Rough notes are fine.</p>
                </div>
              )}
              {data.questions.map((q) => (
                <div key={q.id} className="grid gap-2">
                  <Field label={q.question} hint={q.why} htmlFor={`iv-${q.id}`}>
                    <Textarea
                      id={`iv-${q.id}`}
                      value={draft.answers[q.id]?.text ?? ""}
                      onChange={(e) => setAnswer(q.id, { text: e.target.value })}
                      placeholder="What was the situation, what did you do, and what changed? Leave blank if it doesn't apply."
                      className="min-h-[96px]"
                    />
                  </Field>
                  {(draft.answers[q.id]?.text ?? "").trim() && data.companies.length > 0 && (
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                      <span>This happened at</span>
                      <Select
                        aria-label="Employer for this answer"
                        value={draft.answers[q.id]?.employer ?? "general"}
                        onValueChange={(v) => setAnswer(q.id, { employer: v })}
                        options={[{ value: "general", label: "Not sure / several roles" }, ...data.companies.map((c) => ({ value: c, label: c }))]}
                        className="h-8 w-60"
                      />
                    </div>
                  )}
                </div>
              ))}
            </>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t px-6 py-4">
          <span className="max-w-[16rem] text-xs text-muted-foreground">{payload ? describePayload(payload) : ""}</span>
          <div className="flex gap-2">
            <Button variant="ghost" onClick={skip} disabled={save.isPending}>
              Skip and generate
            </Button>
            {data && (
              <Button
                variant="gradient"
                loading={save.isPending}
                onClick={() => (payload && hasContent(payload) ? save.mutate() : skip())}
              >
                <Sparkles /> Save and generate
              </Button>
            )}
          </div>
        </div>
      </SheetContent>
    </Sheet>
  );
}
