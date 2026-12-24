/** First-run setup: add your resume, confirm what was read, done. Everything else has a sensible
 * start and its own page later, including the fact bank, which is drafted in the background. */
import { AnimatePresence, motion } from "framer-motion";
import { Check } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Logo } from "@/components/layout/Logo";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { useSystem } from "@/lib/api/queries";
import type { UploadResult } from "@/lib/api/types";
import { ROUTES } from "@/lib/routes";
import { cn } from "@/lib/utils";
import { ConfirmStep } from "./components/ConfirmStep";
import { DoneStep } from "./components/DoneStep";
import { ResumeStep } from "./components/ResumeStep";

const STEPS = ["Add your resume", "Confirm it", "Done"];

export default function OnboardingPage() {
  const { data: system } = useSystem();
  const [chosen, setStep] = useState<number | null>(null);
  const [upload, setUpload] = useState<UploadResult | null>(null);
  // Someone whose resume is already in only has their details left to confirm.
  const step = chosen ?? (system?.inputs.resume && !system.inputs.profile ? 1 : 0);
  const ready = !!system && !system.onboarding_needed;

  // Only a setup that starts unfinished here drafts facts: someone already set up who looks in again gets no surprise.
  const firstRun = useRef(false);
  if (system?.onboarding_needed) firstRun.current = true;
  const finished = step === 2 && ready;
  useEffect(() => {
    if (!finished || !firstRun.current) return;
    firstRun.current = false;
    api.post("/api/facts/first-draft").catch(() => undefined); // resumes work without it
  }, [finished]);

  const goTo = (i: number) => {
    setUpload(null);
    setStep(i);
    window.scrollTo({ top: 0 });
  };
  const reachable = [true, !!upload || !!system?.inputs.resume, ready];

  return (
    <div className="min-h-screen bg-canvas">
      <header className="flex h-16 items-center justify-between px-5 sm:px-8">
        <Logo />
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Button asChild variant="ghost" size="sm">
            <Link to={ROUTES.projects}>{step === 2 ? "Close" : "Exit setup"}</Link>
          </Button>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-5 pb-16 pt-4 sm:px-8">
        <nav aria-label="Setup steps">
          <ol className="mb-8 flex items-center gap-2 sm:gap-3">
            {STEPS.map((label, i) => (
              <li key={label} className={cn("flex items-center gap-2 sm:gap-3", i > 0 && "flex-1")}>
                {i > 0 && <span aria-hidden className={cn("h-px flex-1", i <= step ? "bg-primary/50" : "bg-border")} />}
                <button
                  type="button"
                  disabled={!reachable[i] || i === step}
                  aria-current={i === step ? "step" : undefined}
                  onClick={() => goTo(i)}
                  className={cn("flex items-center gap-2 rounded-lg py-1 text-sm", i === step ? "font-medium" : "text-muted-foreground", i !== step && reachable[i] && "hover:text-foreground")}
                >
                  <span
                    className={cn(
                      "flex size-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-medium",
                      i < step || (i === step && step === 2)
                        ? "border-success bg-success text-success-foreground"
                        : i === step
                          ? "border-primary text-primary"
                          : "",
                    )}
                  >
                    {i < step || (i === step && step === 2) ? <Check className="size-3.5" strokeWidth={3} /> : i + 1}
                  </span>
                  <span className={cn("whitespace-nowrap", i !== step && "max-sm:sr-only")}>{label}</span>
                </button>
              </li>
            ))}
          </ol>
        </nav>

        <AnimatePresence mode="wait">
          <motion.div
            key={step}
            initial={{ opacity: 0, x: 12 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -12 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            className="min-w-0"
          >
            {step === 0 && (
              <ResumeStep
                onUploaded={(u) => {
                  goTo(1);
                  setUpload(u);
                }}
                onKeep={() => goTo(1)}
              />
            )}
            {step === 1 && <ConfirmStep upload={upload} onBack={() => goTo(0)} onDone={() => goTo(2)} />}
            {step === 2 && <DoneStep />}
          </motion.div>
        </AnimatePresence>
      </main>
    </div>
  );
}
