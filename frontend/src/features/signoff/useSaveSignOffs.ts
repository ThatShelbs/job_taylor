import { useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { api } from "@/lib/api/client";
import { keys } from "@/lib/api/queries";
import type { SignOff, SignOffAsk } from "@/lib/api/types";
import { toDecisions, type Answers, type Decision } from "./signoff";

/** Save yes and no answers for this and every later resume. */
export function useSaveDecisions() {
  const qc = useQueryClient();
  return useCallback(
    async (items: Decision[]) => {
      if (!items.length) return;
      qc.setQueryData(keys.signoffs, await api.post<{ items: SignOff[] }>("/api/signoffs", { items }));
      qc.invalidateQueries({ queryKey: ["project"] });
    },
    [qc],
  );
}

export function useSaveSignOffs() {
  const save = useSaveDecisions();
  return useCallback((asks: SignOffAsk[], answers: Answers) => save(toDecisions(asks, answers)), [save]);
}
