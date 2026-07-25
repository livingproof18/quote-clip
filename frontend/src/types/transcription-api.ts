export interface TranscriptionRequest {
  youtube_url: string;
  start_seconds: number;
  end_seconds: number;
  include_segments: boolean;
}

export interface TranscriptionClip {
  start_seconds: number;
  end_seconds: number;
  duration_seconds: number;
}

export interface TranscriptionSegment {
  id: number;
  text: string;
  start_seconds: number;
  end_seconds: number;
  source_start_seconds: number;
  source_end_seconds: number;
}

export interface TranscriptionResponse {
  status: "ok";
  text: string;
  language: string | null;
  language_probability: number | null;
  model: string;
  clip: TranscriptionClip;
  segments: TranscriptionSegment[] | null;
}

export type BackendErrorDetail =
  | {
      code: string;
      message: string;
      request_id?: string;
    }
  | Array<{
      loc?: unknown[];
      msg?: string;
      type?: string;
    }>;

export interface BackendErrorResponse {
  detail?: BackendErrorDetail;
  request_id?: string;
}
