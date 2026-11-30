export interface Project {
  id: string;
  name: string;
  created_at: string;
  updated_at: string;
  status: string;
}

export interface Media {
  id: string;
  project_id: string;
  original_name: string;
  size_bytes: number;
  path: string;
  sha256: string | null;
  metadata_json: string | null;
  created_at: string;
  probe_job_id?: string;
}

export interface Job {
  id: string;
  project_id: string | null;
  type: string;
  status: string;
  progress: number;
  message: string;
  error: string | null;
  result_json: string | null;
  created_at: string;
  updated_at: string;
}

export interface Health {
  status: string;
  env: string;
  db: string;
  ffmpeg: string;
  ai_service: string;
}

export interface AiHealth {
  status: string;
  provider: string;
  configured: boolean;
  dry_run: boolean;
  api_key_present: boolean;
}

export interface JobEvent {
  type: string;
  progress?: number;
  message?: string;
  result?: unknown;
}
