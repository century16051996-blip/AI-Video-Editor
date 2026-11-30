import type {
  AiHealth, Analysis, Clip, EditPlanResponse, ExportRecord, Health, Job,
  MatchPlanResponse, MatchScene, Media, Project,
} from "./types";

const API = "/api";

async function parse<T>(res: Response): Promise<T> {
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${await res.text()}`);
  return (await res.json()) as T;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  return parse<T>(await fetch(API + path, init));
}

function jsonBody(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

function patchBody(body: unknown): RequestInit {
  return {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export const api = {
  health: () => req<Health>("/health"),
  aiHealth: async () => parse<AiHealth>(await fetch("/ai/health")),
  projects: {
    list: () => req<Project[]>("/projects"),
    create: (name: string) => req<Project>("/projects", jsonBody({ name })),
  },
  assets: (projectId: string) => req<Media[]>(`/projects/${projectId}/assets`),
  reference: {
    list: (projectId: string) => req<Media[]>(`/projects/${projectId}/reference`),
    analyze: (projectId: string, referenceId?: string) =>
      req<Job>(`/projects/${projectId}/analyze`, jsonBody({ reference_id: referenceId ?? null })),
    analysis: (projectId: string) => req<Analysis | null>(`/projects/${projectId}/analysis`),
  },
  matching: {
    create: (projectId: string) => req<Job>(`/projects/${projectId}/match`, { method: "POST" }),
    get: (projectId: string) => req<MatchPlanResponse | null>(`/projects/${projectId}/matching`),
    decide: (planId: string, sceneId: string, decision: string, clipId?: string) =>
      req<MatchScene>(`/match-plans/${planId}/scenes/${sceneId}`, patchBody({
        decision, clip_id: clipId ?? null,
      })),
  },
  editor: {
    create: (projectId: string) => req<EditPlanResponse>(`/projects/${projectId}/edit-plan`, { method: "POST" }),
    get: (projectId: string) => req<EditPlanResponse | null>(`/projects/${projectId}/edit-plan`),
    save: (projectId: string, body: unknown) =>
      req<EditPlanResponse>(`/projects/${projectId}/edit-plan`, patchBody(body)),
  },
  exports: {
    create: (projectId: string, body: unknown) =>
      req<Job>(`/projects/${projectId}/export`, jsonBody(body)),
    list: (projectId: string) => req<ExportRecord[]>(`/projects/${projectId}/exports`),
  },
  clips: {
    analyze: (projectId: string, assetIds?: string[]) =>
      req<Job[]>(`/projects/${projectId}/assets/analyze`, jsonBody({ asset_ids: assetIds ?? null })),
    list: (projectId: string, search?: string, favoriteOnly = false) => {
      const params = new URLSearchParams();
      if (search?.trim()) params.set("search", search.trim());
      if (favoriteOnly) params.set("favorite", "true");
      const suffix = params.toString();
      return req<Clip[]>(`/projects/${projectId}/clips${suffix ? `?${suffix}` : ""}`);
    },
    patch: (clipId: string, body: { favorite?: boolean; caption?: string }) =>
      req<Clip>(`/clips/${clipId}`, patchBody(body)),
    proxy: (clipId: string) => req<Job>(`/clips/${clipId}/proxy`, { method: "POST" }),
  },
  upload: {
    reference: (projectId: string, file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return req<Media>(`/projects/${projectId}/reference`, { method: "POST", body: fd });
    },
    assets: (projectId: string, files: File[]) => {
      const fd = new FormData();
      files.forEach((file) => fd.append("files", file));
      return req<Media[]>(`/projects/${projectId}/assets`, { method: "POST", body: fd });
    },
  },
  jobs: {
    list: (projectId?: string) =>
      req<Job[]>(`/jobs${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ""}`),
    cancel: (id: string) => req<{ job_id: string }>(`/jobs/${id}/cancel`, { method: "POST" }),
    eventsUrl: (id: string) => `${API}/jobs/${id}/events`,
  },
};
