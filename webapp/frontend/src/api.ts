import type { DetectionConfig, JobState, LiveFrame, ResultPayload, SequenceInfo } from "./types";

export const API_BASE = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000";
export const WS_BASE = API_BASE.replace(/^http/, "ws");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  if (!response.ok) {
    let message = `İstek başarısız (${response.status})`;
    try {
      const body = await response.json();
      message = typeof body.detail === "string" ? body.detail : message;
    } catch { /* API dışı hata gövdesi */ }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export const getHealth = () => request<{ status: string; service: string; timestamp: string }>("/api/health");
export const getConfig = () => request<{ algorithm: string; methods: string[]; defaults: DetectionConfig; limits: Record<string, unknown> }>("/api/config");
export const getSequences = () => request<{ root_available: boolean; sequences: SequenceInfo[] }>("/api/sequences");
export const getResults = () => request<ResultPayload>("/api/results");

export async function createLiveSession(config: DetectionConfig) {
  return request<{ id: string; status: string; stream_url: string }>("/api/live-sessions", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(config),
  });
}

export const updateLiveConfig = (id: string, config: DetectionConfig) => request(`/api/live-sessions/${id}/config`, {
  method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(config),
});
export const stopLiveSession = (id: string) => request(`/api/live-sessions/${id}`, { method: "DELETE" });

export async function uploadVideo(file: File, config: DetectionConfig): Promise<JobState> {
  const data = new FormData();
  data.append("file", file);
  data.append("threshold_method", config.threshold_method);
  data.append("threshold", String(config.threshold));
  data.append("blur_kernel", String(config.blur_kernel));
  data.append("min_area", String(config.min_area));
  return request<JobState>("/api/video-jobs", { method: "POST", body: data });
}

export const createExperiment = (sequences: string[], methods: string[], config: DetectionConfig) => request<JobState>("/api/experiments", {
  method: "POST", headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ sequences, methods, config }),
});
export const getJob = (id: string, experiment = false, afterPreview?: number) => {
  const query = afterPreview === undefined ? "" : `?after_preview_id=${afterPreview}`;
  return request<JobState>(`${experiment ? "/api/experiments" : "/api/jobs"}/${id}${query}`);
};
export const cancelJob = (id: string) => request(`/api/jobs/${id}/cancel`, { method: "POST" });

export function createLiveSocket(id: string, onFrame: (frame: LiveFrame) => void, onClose: () => void) {
  const socket = new WebSocket(`${WS_BASE}/api/live-sessions/${id}/stream`);
  socket.onmessage = (event) => {
    try { onFrame(JSON.parse(event.data) as LiveFrame); }
    catch { onFrame({ type: "error", message: "Canlı akış yanıtı okunamadı." }); }
  };
  socket.onclose = onClose;
  return socket;
}

