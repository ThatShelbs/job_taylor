import { Check, X } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { SignOffAsk } from "@/lib/api/types";
import { cn } from "@/lib/utils";
import { askKey, withDetail, type Answers } from "./signoff";

const GROUPS = [
  { match: "basic", title: "Everyday for this work", hint: "Most people doing your job have these, so they're on. Tap any that isn't true for you." },
  { match: "close", title: "Close to what you've done", hint: "Say yes to anything you could talk about in an interview. If you name the job you used it in, it counts for more." },
  { match: "ask", title: "Not in your material", hint: "Common for people with your titles. Have you done it?" },
] as const;

/** Cards shown per group before "Show more". They arrive with what the posting wants most first. */
const SHOWN = 5;

/** Grey-area skills to say yes or no to. The wording is the candidate's to change. */
export function SignOffList({
  asks,
  answers,
  companies,
  onChange,
}: {
  asks: SignOffAsk[];
  answers: Answers;
  /** Employers to choose from when saying where a skill was used. */
  companies: string[];
  onChange: (a: Answers) => void;
}) {
  const [expanded, setExpanded] = useState<string[]>([]);
  const set = (ask: SignOffAsk, status: "yes" | "no") => {
    const next = { ...answers };
    if (next[ask.skill]?.status === status) delete next[ask.skill];
    else next[ask.skill] = { status, line: next[ask.skill]?.line ?? ask.line };
    onChange(next);
  };
  const details = asks.filter((a) => a.match === "detail");
  return (
    <div className="grid gap-7">
      {details.length > 0 && (
        <section aria-label="Add a number">
          <h3 className="text-sm font-semibold">Add a number, get more calls</h3>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Recruiters stop at specifics, and only you have these. A rough figure you can stand behind is fine. Skip any you don't know.
          </p>
          <div className="mt-3 grid gap-3">
            {details.map((a) => (
              <label key={askKey(a)} className="grid gap-1 text-sm">
                {a.because}
                <Input
                  value={answers[askKey(a)]?.line ?? ""}
                  onChange={(e) => onChange(withDetail(answers, a, e.target.value))}
                  placeholder={a.example ? `Such as: ${a.example}` : undefined}
                />
              </label>
            ))}
          </div>
        </section>
      )}
      {GROUPS.map((g) => {
        const items = asks.filter((a) => a.match === g.match);
        if (!items.length) return null;
        const chips = items.filter((a) => a.match === "basic" && !a.line);
        const all = items.filter((a) => !chips.includes(a));
        // Everyday ones start as yes, so they are never tucked away; one or two left over aren't worth a button.
        const cards = g.match === "basic" || expanded.includes(g.match) || all.length <= SHOWN + 2 ? all : all.slice(0, SHOWN);
        const hidden = all.length - cards.length;
        const undecided = cards.filter((a) => !answers[a.skill]); // "Yes to all" only answers what is on screen
        return (
          <section key={g.match} aria-label={g.title}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold">{g.title}</h3>
                <p className="mt-0.5 text-sm text-muted-foreground">{g.hint}</p>
              </div>
              {g.match === "close" && undecided.length > 1 && (
                <Button
                  size="sm"
                  variant="ghost"
                  className="shrink-0"
                  onClick={() => onChange({ ...answers, ...Object.fromEntries(undecided.map((a) => [a.skill, { status: "yes" as const, line: a.line }])) })}
                >
                  Yes to all
                </Button>
              )}
            </div>
            {chips.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {chips.map((a) => {
                  const on = answers[a.skill]?.status === "yes";
                  return (
                    <button
                      key={a.skill}
                      type="button"
                      aria-pressed={on}
                      title={a.because}
                      onClick={() => set(a, on ? "no" : "yes")}
                      className={cn(
                        "inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-[13px] font-medium transition-colors",
                        on ? "border-success/50 bg-success/15 text-success" : "text-muted-foreground line-through hover:text-foreground",
                      )}
                    >
                      {on ? <Check className="size-3.5" /> : <X className="size-3.5" />} {a.skill}
                    </button>
                  );
                })}
              </div>
            )}
            <ul className={cn("mt-3 grid gap-2", !cards.length && "hidden")}>
              {cards.map((a) => {
                const answer = answers[a.skill];
                return (
                  <li key={a.skill} className={cn("rounded-lg border px-3 py-2.5 transition-colors", answer?.status === "yes" && "border-success/40 bg-success/[0.05]", answer?.status === "no" && "opacity-60")}>
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="text-sm font-medium">{a.skill}</div>
                        <p className="mt-0.5 text-[13px] leading-snug text-muted-foreground">{a.because}</p>
                      </div>
                      <div className="flex shrink-0 gap-1" role="group" aria-label={a.skill}>
                        <Choice label="Yes" icon={Check} on={answer?.status === "yes"} tone="yes" onClick={() => set(a, "yes")} />
                        <Choice label="No" icon={X} on={answer?.status === "no"} tone="no" onClick={() => set(a, "no")} />
                      </div>
                    </div>
                    {answer?.status === "yes" && a.line && (
                      <label className="mt-2 block text-xs text-muted-foreground">
                        How it could read{a.employer !== "general" && ` at ${a.employer}`}. Change it to fit, or clear it to list the skill only.
                        <Textarea
                          value={answer.line}
                          onChange={(e) => onChange({ ...answers, [a.skill]: { ...answer, line: e.target.value } })}
                          className="mt-1 min-h-[56px] text-[13px] text-foreground"
                        />
                      </label>
                    )}
                    {answer?.status === "yes" && !a.line && companies.length > 0 && (
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                        <span>Used at</span>
                        <Select
                          aria-label={`Where you used ${a.skill}`}
                          value={answer.employer ?? "general"}
                          onValueChange={(employer) => onChange({ ...answers, [a.skill]: { ...answer, employer } })}
                          options={[{ value: "general", label: "No one job" }, ...companies.map((c) => ({ value: c, label: c }))]}
                          className="h-8 w-52"
                        />
                        {answer.employer && answer.employer !== "general" && (
                          <Input
                            aria-label={`What you used ${a.skill} for`}
                            value={answer.line}
                            onChange={(e) => onChange({ ...answers, [a.skill]: { ...answer, line: e.target.value } })}
                            placeholder="What for? A few words puts it in a bullet, not just the skills list"
                            className="h-8 text-[13px] text-foreground"
                          />
                        )}
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
            {hidden > 0 && (
              <Button size="sm" variant="ghost" className="mt-2" onClick={() => setExpanded([...expanded, g.match])}>
                Show {hidden} more
              </Button>
            )}
          </section>
        );
      })}
    </div>
  );
}

function Choice({ label, icon: Icon, on, tone, onClick }: { label: string; icon: typeof Check; on: boolean; tone: "yes" | "no"; onClick: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={cn(
        "inline-flex h-8 items-center gap-1 rounded-md border px-2.5 text-[13px] font-medium text-muted-foreground transition-colors hover:text-foreground",
        on && tone === "yes" && "border-success/50 bg-success/15 text-success hover:text-success",
        on && tone === "no" && "bg-secondary text-foreground",
      )}
    >
      <Icon className="size-3.5" /> {label}
    </button>
  );
}
