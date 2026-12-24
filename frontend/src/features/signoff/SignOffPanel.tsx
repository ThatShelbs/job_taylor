import { useMutation } from "@tanstack/react-query";
import { Sparkles, Target } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent } from "@/components/ui/dialog";
import { useSignOffs } from "@/lib/api/queries";
import type { ResumeResult } from "@/lib/api/types";
import { approvedCount, backing, openAsks, startingAnswers, type Answers } from "./signoff";
import { SignOffList } from "./SignOffList";
import { useSaveSignOffs } from "./useSaveSignOffs";

/**
 * The grey areas of this posting, on a finished resume: a one-line invitation, and a panel to say
 * yes or no in. `onApproved` rewrites the resume with everything that was approved.
 */
export function SignOffPanel({ result, onApproved }: { result: ResumeResult; onApproved: () => void }) {
  const { data } = useSignOffs();
  const save = useSaveSignOffs();
  const [open, setOpen] = useState(false);
  const [changed, setChanged] = useState<Answers | null>(null);
  const asks = openAsks(result.signoffs, data?.items);
  const answers = changed ?? startingAnswers(asks);
  const yes = approvedCount(answers);
  const { backed, total } = backing(result);

  const submit = useMutation({
    mutationFn: () => save(asks, answers),
    onSuccess: () => {
      setOpen(false);
      setChanged(null);
      if (yes) onApproved();
      else toast.success("Saved. You won't be asked about those again.");
    },
    onError: (e) => toast.error((e as Error).message),
  });

  if (!data || !asks.length) return null;
  return (
    <>
      <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border border-primary/30 bg-primary/[0.05] px-4 py-3 text-sm">
        <Target className="size-4 shrink-0 text-primary" />
        <p className="min-w-0 flex-1 basis-64">
          <span className="font-medium">Get closer to this posting.</span>{" "}
          <span className="text-muted-foreground">
            It asks for {total} things and your resume backs {backed}. {asks.length} more {asks.length === 1 ? "is" : "are"} your call.
          </span>
        </p>
        <Button size="sm" onClick={() => setOpen(true)}>
          Review {asks.length}
        </Button>
      </div>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent className="sm:max-w-2xl" aria-describedby={undefined}>
          <div className="border-b px-6 py-5">
            <h2 className="flex items-center gap-2 text-lg font-semibold tracking-tight">
              <Target className="size-5 text-primary" /> Get closer to this posting
            </h2>
            <p className="mt-1 text-sm text-muted-foreground">
              You know what you can do better than your old resume does. Your answers are saved, so you won't be asked twice.
            </p>
          </div>
          <div className="flex-1 overflow-y-auto px-6 py-5">
            <SignOffList asks={asks} answers={answers} companies={[...new Set(result.experience.map((e) => e.company))]} onChange={setChanged} />
            <p className="mt-6 text-xs text-muted-foreground">
              Degrees, certifications and years of experience aren't offered here, because employers check them. If you have one the posting wants, add it to your profile.
            </p>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t px-6 py-4">
            <span className="text-xs text-muted-foreground">Your current version stays in History.</span>
            <Button variant="gradient" loading={submit.isPending} disabled={!Object.keys(answers).length} onClick={() => submit.mutate()}>
              <Sparkles /> {yes ? `Rewrite with these ${yes}` : "Save my answers"}
            </Button>
          </div>
        </SheetContent>
      </Sheet>
    </>
  );
}
