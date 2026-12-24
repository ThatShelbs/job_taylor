import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Check } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ResumeDropzone } from "@/features/resume/components/ResumeDropzone";
import { api } from "@/lib/api/client";
import { useSystem } from "@/lib/api/queries";
import type { UploadResult } from "@/lib/api/types";
import { ROUTES } from "@/lib/routes";
import { StepHeader } from "./StepHeader";

export function ResumeStep({ onUploaded, onKeep }: { onUploaded: (u: UploadResult) => void; onKeep: () => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const { data: system } = useSystem();
  const [replace, setReplace] = useState(false);
  const sample = useMutation({
    mutationFn: () => api.post("/api/demo/load"),
    onSuccess: async () => {
      await qc.invalidateQueries();
      toast.success("Sample data loaded. Clear it from the banner when you're ready for your own.");
      navigate(ROUTES.projects);
    },
    onError: (e: Error) => toast.error(e.message),
  });
  const current = system?.inputs.resume;

  return (
    <div>
      <StepHeader title="Start with the resume you have">
        Job Taylor finds roles that fit and tailors your real experience to each one. It only ever uses what's true about you, and saves your files on this computer. Setup takes about two minutes.
      </StepHeader>
      {current && !replace ? (
        <Card className="flex flex-wrap items-center gap-4 p-5">
          <div className="flex size-10 items-center justify-center rounded-xl bg-success/10">
            <Check className="size-5 text-success" />
          </div>
          <div className="min-w-0 flex-1">
            <div className="font-medium">Your resume is already here</div>
            <div className="truncate text-sm text-muted-foreground">{current}</div>
          </div>
          <div className="flex gap-2 max-sm:w-full">
            <Button variant="outline" onClick={() => setReplace(true)}>
              Replace it
            </Button>
            <Button onClick={onKeep}>
              Continue <ArrowRight />
            </Button>
          </div>
        </Card>
      ) : (
        <ResumeDropzone onUploaded={onUploaded} />
      )}
      {(!system || (system.onboarding_needed && !current && !system.inputs.profile)) && (
        <p className="mt-6 text-sm text-muted-foreground">
          Just looking?{" "}
          <button
            type="button"
            className="font-medium text-primary underline-offset-4 hover:underline disabled:opacity-60"
            disabled={sample.isPending}
            onClick={() => sample.mutate()}
          >
            {sample.isPending ? "Loading the sample..." : "Try it with a made-up applicant"}
          </button>
          . You can clear it at any time.
        </p>
      )}
    </div>
  );
}
