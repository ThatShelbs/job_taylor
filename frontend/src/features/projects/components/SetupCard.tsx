import { ArrowRight, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { Glints } from "@/components/shared/brand";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ROUTES } from "@/lib/routes";

/** Shown until there is a resume and profile to tailor from. `resume` is true when only the profile is missing. */
export function SetupCard({ resume }: { resume: boolean }) {
  return (
    <Card className="relative mt-6 overflow-hidden border-primary/25">
      <div className="absolute inset-0 bg-gradient-to-br from-brand-sea/[0.16] via-brand-brass/[0.06] to-transparent" />
      <div className="thread-rule absolute inset-x-0 top-0 h-[3px]" />
      <Glints count={3} />
      <div className="relative flex flex-col gap-5 p-6 md:flex-row md:items-center">
        <div className="bg-brand-gradient flex size-12 shrink-0 items-center justify-center rounded-2xl shadow-lift">
          <Sparkles className="size-5" />
        </div>
        <div className="flex-1">
          <h2 className="text-base font-semibold tracking-tight">{resume ? "Your resume is in. Now check your details" : "Start with the resume you already have"}</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {resume
              ? "Confirm your contact details and skills, and you can tailor your first resume."
              : "Upload it and check your details. Every resume Job Taylor writes comes from your own experience, never made up. It takes about two minutes."}
          </p>
        </div>
        <Button asChild>
          <Link to={ROUTES.welcome}>
            {resume ? "Finish setup" : "Start setup"} <ArrowRight />
          </Link>
        </Button>
      </div>
    </Card>
  );
}
