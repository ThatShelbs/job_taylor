import type { JobSummary } from "@/lib/api/types";

export interface TrackOptions {
  title?: string;
  open?: boolean;
  coverLetter?: boolean;
  /** A function is asked when the job ends; null says nothing (the result is already on screen). */
  successMessage?: string | (() => string | null);
  onSuccess?: (job: JobSummary) => void;
  /** The job failed or was cancelled (`job.status` says which), so nothing was produced. */
  onFailure?: (job: JobSummary) => void;
}

export interface Tracked {
  job: JobSummary;
  opts: TrackOptions;
}

export interface JobActions {
  track: (job: JobSummary, opts?: TrackOptions) => void;
  open: (jobId: string) => void;
}
