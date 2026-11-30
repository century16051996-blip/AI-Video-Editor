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

export interface Scene {
  id: string;
  index: number;
  start: number;
  end: number;
  duration: number;
  stage: string | null;
  transition_in: string;
  visual: Record<string, number | null>;
  motion: { type: string; magnitude: number; zoom_ratio: number | null };
  objects: Array<{ name: string }> | null;
  actions: string[] | null;
  caption: string | null;
  on_screen_text: string | null;
  ai_status: string;
  confidence: number | null;
  evidence_frame: string | null;
}

export interface Stage {
  name: string;
  start: number;
  end: number;
  scene_ids: string[];
  rationale: string;
}

export interface Analysis {
  version: number;
  project_id: string;
  reference_id: string;
  meta: {
    duration_sec: number;
    fps: number | null;
    frame_count: number;
    width: number;
    height: number;
    aspect: string | null;
  };
  scenes: Scene[];
  stages: Stage[];
  audio: {
    source: string;
    duration_sec: number;
    rms_mean: number;
    rms_peak: number;
    silence_ratio: number;
    onset_count: number;
    bpm: number | null;
    sound_type_proxy: string;
    transcript: Array<{ start: number | null; end: number | null; text: string }> | null;
    transcript_status: string;
  };
  storyboard: unknown[];
  sources: Record<string, string>;
  generated_at: string;
}

export interface ClipFeatures {
  visual: { brightness: number | null; saturation: number | null; colorfulness: number | null; sharpness: number | null };
  motion: { type: string; magnitude: number; zoom_ratio: number | null; source?: string };
  quality_source: string;
  category: string;
  angle_proxy: string;
  ai_status: string;
  confidence?: number | null;
  objects?: Array<{ name: string }> | null;
  actions?: string[] | null;
}

export interface Clip {
  id: string;
  asset_id: string;
  start_sec: number;
  end_sec: number;
  thumbnail: string | null;
  proxy_path: string | null;
  features_json: string;
  caption: string | null;
  quality_score: number | null;
  favorite: number;
  asset_name: string;
  asset_path: string | null;
  created_at: string;
}
