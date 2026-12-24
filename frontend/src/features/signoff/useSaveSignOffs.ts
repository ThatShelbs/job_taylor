import { useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { api } from "@/lib/api/client";
import { keys } from "@/lib/api/queries";
import type { SignOff, SignOffAsk } from "@/lib/api/types";
import { toDecisions, type Answers } from "./signoff";

/** Save the answers for this and every later resume. */
export function useSaveSignOffs() {
  const qc = useQueryClient();
  return useCallback(
    async (asks: SignOffAsk[], answers: Answers) => {
      const items = toDecisions(asks, answers);
      if (!items.length) return;
      qc.setQueryData(keys.signoffs, await api.post<{ items: SignOff[] }>("/api/signoffs", { items }));
      qc.invalidateQueries({ queryKey: ["project"] });
    },
    [qc],
  );
}
