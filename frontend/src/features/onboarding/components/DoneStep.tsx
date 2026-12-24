import { Check, Plus, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { Glints } from "@/components/shared/brand";
import { Button } from "@/components/ui/button";
import { ROUTES } from "@/lib/routes";

export function DoneStep() {
  return (
    <div className="grid place-items-center py-6 text-center sm:py-10">
      <div className="relative px-10 py-6">
        <Glints />
        <div className="absolute inset-6 rounded-full bg-primary/25 blur-2xl" />
        <div className="bg-brand-gradient relative flex size-16 items-center justify-center rounded-2xl shadow-lift">
          <Check className="size-7" />
        </div>
      </div>
      <h1 className="mt-4 text-2xl font-semibold tracking-tight sm:text-3xl">You're all set</h1>
      <p className="mt-2 max-w-md text-sm leading-relaxed text-muted-foreground">
        Paste a job posting and Job Taylor will tailor your resume to it in a minute or two. No posting yet? Let it look for roles that fit.
      </p>
      <div className="mt-8 flex w-full flex-col justify-center gap-2 sm:w-auto sm:flex-row">
        <Button asChild variant="gradient" size="lg">
          <Link to={ROUTES.newProject}>
            <Plus /> Tailor my first resume
          </Link>
        </Button>
        <Button asChild variant="outline" size="lg">
          <Link to={ROUTES.jobSearch}>
            <Search /> Find jobs for me
          </Link>
        </Button>
      </div>
      <p className="mt-8 max-w-md text-xs leading-relaxed text-muted-foreground">
        Done something your resume doesn't mention? Add it to{" "}
        <Link to={ROUTES.profile} className="font-medium text-primary underline-offset-4 hover:underline">
          your profile
        </Link>{" "}
        whenever it comes to mind.
      </p>
    </div>
  );
}
