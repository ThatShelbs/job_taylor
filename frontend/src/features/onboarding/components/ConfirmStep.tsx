import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Check, Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { SortableItems } from "@/components/shared/SortableItems";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { ResumeFlow } from "@/features/resume/components/ResumeFlow";
import { api } from "@/lib/api/client";
import { keys, useProfile } from "@/lib/api/queries";
import type { ProfilePayload, ResumePayload, UploadResult } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { contactProblems, fillContact, firstProfile, type Contact } from "../profile";
import { StepHeader } from "./StepHeader";

const FIELDS: { key: keyof Contact; label: string; hint?: string; type?: string; autoComplete?: string; wide?: boolean }[] = [
  { key: "name", label: "Full name", autoComplete: "name" },
  { key: "email", label: "Email", type: "email", autoComplete: "email" },
  { key: "phone", label: "Phone", autoComplete: "tel" },
  { key: "location", label: "Location", hint: "City, State" },
  { key: "linkedin", label: "LinkedIn", hint: "Optional. Becomes a clickable link.", wide: true },
];

/** One page, one save: the contact details and, after an upload, everything read from the resume. */
export function ConfirmStep({ upload, onBack, onDone }: { upload: UploadResult | null; onBack: () => void; onDone: () => void }) {
  const qc = useQueryClient();
  const { data: profile } = useProfile();
  const [contact, setContact] = useState<Contact | null>(null);
  const [extras, setExtras] = useState<string[] | null>(null);
  const card = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (profile && !contact) setContact(fillContact(profile.profile.contact, upload?.prefill ?? null));
  }, [profile, contact, upload]);

  const save = useMutation({
    mutationFn: async () => {
      if (profile?.exists) return api.put<ProfilePayload>("/api/profile", { ...profile.profile, contact: contact! });
      const resume = await api.get<ResumePayload>("/api/resume");
      return api.put<ProfilePayload>("/api/profile", firstProfile(contact!, resume.structure, extras ?? []));
    },
    onSuccess: (r) => {
      qc.setQueryData(keys.profile, r);
      void qc.invalidateQueries({ queryKey: keys.system });
      onDone();
    },
    onError: (e) => {
      card.current?.scrollIntoView({ block: "center", behavior: "smooth" });
      toast.error("Check your contact details", { description: (e as Error).message });
    },
  });

  if (!contact) return <Skeleton className="h-96" />;
  const problems = contactProblems(contact);

  return (
    <div>
      <StepHeader title={upload ? "Check what we read" : "Check your contact details"}>
        {upload
          ? "Fix anything that looks off. Employers, titles and dates are copied into every resume exactly as they are here."
          : "These go at the top of every resume and cover letter."}
      </StepHeader>
      <div className="grid grid-cols-1 gap-5">
        <Card ref={card} className="scroll-mt-6 p-5">
          <h2 className="text-sm font-semibold">Contact</h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {FIELDS.map((f) => (
              <Field
                key={f.key}
                label={f.label}
                htmlFor={`setup-${f.key}`}
                hint={f.hint}
                error={f.key === "name" || f.key === "email" ? problems[f.key] : undefined}
                className={cn("content-start", f.wide && "sm:col-span-2")}
              >
                <Input
                  id={`setup-${f.key}`}
                  type={f.type}
                  autoComplete={f.autoComplete}
                  value={contact[f.key]}
                  onChange={(e) => setContact({ ...contact, [f.key]: e.target.value })}
                />
              </Field>
            ))}
          </div>
          {!profile?.exists && (
            <div className="mt-5 border-t pt-4">
              {extras ? (
                <>
                  <h3 className="text-[13px] font-medium">True, but not on your resume</h3>
                  <p className="mb-2 mt-0.5 text-xs text-muted-foreground">
                    A result, a project, an award. Resumes can draw on these too, and you can add more under Profile at any time.
                  </p>
                  <SortableItems items={extras} onChange={setExtras} placeholder="Something specific and true, with a number if you have one" />
                </>
              ) : (
                <Button variant="ghost" size="sm" className="-ml-2 text-muted-foreground" onClick={() => setExtras([""])}>
                  <Plus /> Add something your resume leaves out
                </Button>
              )}
            </div>
          )}
        </Card>

        {upload ? (
          <div className={cn("min-w-0", save.isPending && "pointer-events-none opacity-60")}>
            <ResumeFlow initialUpload={upload} confirmLabel="Looks right" onConfirmed={() => save.mutate()} onCancel={onBack} />
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <Button variant="ghost" onClick={onBack}>
              <ArrowLeft /> Back
            </Button>
            <Button className="ml-auto" loading={save.isPending} disabled={!!problems.name || !!problems.email} onClick={() => save.mutate()}>
              <Check /> Looks right
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
