export type DetectionConfig = {
  threshold_method: "Sabit Threshold" | "Otsu Threshold";
  threshold: number;
  blur_kernel: number;
  min_area: number;
};

export type SequenceInfo = {
  name: string;
  available: boolean;
  input_frames?: number;
  ground_truth_frames?: number;
  temporal_roi?: [number, number];
};

export type PreviewSet = {
  original?: string;
  gray?: string;
  mask?: string;
  ground_truth?: string | null;
  prediction?: string;
  annotated?: string;
  frame_id?: number;
  gt_status?: string;
};

export type JobState = {
  id: string;
  kind: "video" | "experiment";
  status: string;
  progress: number;
  processed_frames: number;
  total_frames: number;
  detections: number;
  current_frame?: number | null;
  current_sequence?: string | null;
  current_method?: string | null;
  message?: string;
  error?: string | null;
  preview_id: number;
  preview?: PreviewSet | null;
  result?: Record<string, unknown> | null;
  results?: Record<string, string>[];
  processing_ms?: number;
  average_processing_ms?: number;
  fps?: number;
  source_fps?: number;
  width?: number;
  height?: number;
  filename?: string;
  threshold_used?: number | null;
};

export type ResultPayload = {
  final_results: Record<string, string>[];
  web_experiments: Record<string, string>[];
  live_measurements: Record<string, string>[];
};

export type LiveFrame = {
  type: "frame" | "error";
  message?: string;
  method?: string;
  frame_index?: number;
  detections?: number;
  threshold_used?: number | null;
  fps?: number;
  processing_ms?: number;
  gray?: string;
  mask?: string;
  annotated?: string;
};

