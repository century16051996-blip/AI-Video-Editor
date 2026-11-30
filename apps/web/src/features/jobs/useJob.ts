import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import type { JobEvent } from "../../lib/types";

const EVENTS = ["state", "running", "progress", "succeeded", "failed", "cancelled", "cancelling"];

export function useJob(jobId: string | null): JobEvent | null {
  const [event, setEvent] = useState<JobEvent | null>(null);

  useEffect(() => {
    if (!jobId) {
      setEvent(null);
      return;
    }
    const source = new EventSource(api.jobs.eventsUrl(jobId));
    const handler = (e: MessageEvent<string>) => {
      try {
        setEvent({ type: e.type, ...(JSON.parse(e.data) as Partial<JobEvent>) });
      } catch {
        setEvent({ type: e.type, message: e.data });
      }
    };
    EVENTS.forEach((name) => source.addEventListener(name, handler));
    return () => {
      EVENTS.forEach((name) => source.removeEventListener(name, handler));
      source.close();
    };
  }, [jobId]);

  return event;
}
