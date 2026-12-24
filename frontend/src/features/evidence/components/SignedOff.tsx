import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Handshake, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { EmptyState } from "@/components/shared/EmptyState";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "@/lib/api/client";
import { keys, useSignOffs } from "@/lib/api/queries";
import type { SignOff } from "@/lib/api/types";

/** Everything the candidate said yes or no to, and a way to take it back. */
export function SignedOff() {
  const qc = useQueryClient();
  const { data } = useSignOffs();
  const forget = useMutation({
    mutationFn: (n: number) => api.del<{ items: SignOff[] }>(`/api/signoffs/${n}`),
    onSuccess: (d) => {
      qc.setQueryData(keys.signoffs, d);
      qc.invalidateQueries({ queryKey: ["project"] });
    },
    onError: (e) => toast.error((e as Error).message),
  });
  if (!data) return null;
  if (!data.items.length)
    return (
      <EmptyState
        icon={Handshake}
        title="Nothing signed off yet"
        description="When a posting asks for something close to your experience, the app asks you about it. Your answers are kept here."
      />
    );
  return (
    <div className="grid gap-5">
      {(["yes", "no"] as const).map((status) => {
        const items = data.items.filter((i) => i.status === status);
        if (!items.length) return null;
        return (
          <section key={status}>
            <h3 className="text-sm font-semibold">{status === "yes" ? "You said yes" : "You said no"}</h3>
            <p className="mb-2 mt-0.5 text-sm text-muted-foreground">
              {status === "yes" ? "Used whenever a posting asks for it. Be ready to talk about each one." : "Kept off every resume. Remove one to be asked again."}
            </p>
            <Card className="divide-y">
              {items.map((i) => (
                <div key={i.n} className="flex items-start gap-3 px-4 py-3">
                  <div className="min-w-0 flex-1 text-sm">
                    <div className="font-medium">{i.skill}</div>
                    {(i.line || i.employer !== "general") && (
                      <p className="mt-0.5 text-muted-foreground">
                        {[i.line.replace(`${i.skill}: `, ""), i.employer !== "general" && i.employer].filter(Boolean).join(" · ")}
                      </p>
                    )}
                  </div>
                  <Button size="icon" variant="ghost" aria-label={`Remove ${i.skill}`} disabled={forget.isPending} onClick={() => forget.mutate(i.n)}>
                    <Trash2 />
                  </Button>
                </div>
              ))}
            </Card>
          </section>
        );
      })}
    </div>
  );
}
