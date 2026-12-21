import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { ElementType, ReactNode } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, Line, LineChart,
  ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis,
} from "recharts";
import {
  Activity, AlertCircle, ArrowDownToLine, ArrowUpRight, BarChart3, Bell, Camera, Check,
  CheckCircle2, ChevronDown, CircleHelp, Clock3, Download, ExternalLink,
  FileVideo2, Filter, Gauge, Image as ImageIcon, LoaderCircle, Play,
  RotateCcw, ScanLine, Search, ShieldCheck, SlidersHorizontal, Square,
  Target, Waves,
} from "lucide-react";
import {
  cancelJob, createExperiment, createLiveSession, createLiveSocket,
  getJob, getResults, getSequences, stopLiveSession, updateLiveConfig, uploadVideo,
} from "./api";
import type {
  DetectionConfig, JobState, LiveFrame, PreviewSet, ResultPayload, SequenceInfo,
} from "./types";

const FIXED = "#2f6fdb";
const OTSU = "#00a6a6";
const GRAPHITE = "#26364a";
const terminal = new Set(["completed", "failed", "cancelled"]);
const finalNames = ["office", "winterStreet", "streetCornerAtNight", "fountain02", "turnpike_0_5fps", "backdoor", "highway"];
const DEFAULT_DETECTION_CONFIG: DetectionConfig = { threshold_method: "Sabit Threshold", threshold: 25, blur_kernel: 21, min_area: 600 };

function loadDetectionConfig(): DetectionConfig {
  try {
    const parsed = JSON.parse(localStorage.getItem("sudenaz-detection-config") ?? "null") as Partial<DetectionConfig> | null;
    if (!parsed) return { ...DEFAULT_DETECTION_CONFIG };
    const allowedKernels = [1, 3, 5, 7, 9, 11, 15, 21, 25, 31, 51];
    return {
      threshold_method: parsed.threshold_method === "Otsu Threshold" ? "Otsu Threshold" : "Sabit Threshold",
      threshold: Number.isFinite(Number(parsed.threshold)) ? Math.min(255, Math.max(0, Number(parsed.threshold))) : DEFAULT_DETECTION_CONFIG.threshold,
      blur_kernel: allowedKernels.includes(Number(parsed.blur_kernel)) ? Number(parsed.blur_kernel) : DEFAULT_DETECTION_CONFIG.blur_kernel,
      min_area: Number.isFinite(Number(parsed.min_area)) ? Math.min(10000, Math.max(0, Number(parsed.min_area))) : DEFAULT_DETECTION_CONFIG.min_area,
    };
  } catch {
    return { ...DEFAULT_DETECTION_CONFIG };
  }
}

const number = (value: unknown): number | null => {
  if (value === null || value === undefined || value === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
};
const fmt = (value: unknown, digits = 2) => {
  const parsed = number(value);
  return parsed === null ? "—" : new Intl.NumberFormat("tr-TR", { maximumFractionDigits: digits }).format(parsed);
};
const pct = (value: unknown) => {
  const parsed = number(value);
  return parsed === null ? "—" : `${(parsed * 100).toFixed(1)}%`;
};
const percentValue = (value: unknown) => {
  const parsed = number(value);
  return parsed === null ? "—" : `${parsed.toFixed(2)}%`;
};
const rowsOnly = (rows: Record<string, string>[]) => rows.filter(row => row.sequence !== "MACRO_AVERAGE");
const imageUrl = (data?: string | null) => data ? `data:image/jpeg;base64,${data}` : undefined;

function useResults() {
  const [data, setData] = useState<ResultPayload | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const refresh = useCallback(async () => {
    try { setData(await getResults()); setError(""); }
    catch (err) { setError(err instanceof Error ? err.message : "Sonuçlar yüklenemedi."); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);
  return { data, error, loading, refresh };
}

function ErrorBanner({ children }: { children: ReactNode }) {
  return <div className="alert alert-error"><AlertCircle size={18} /><span>{children}</span></div>;
}

function EmptyState({ title, description, compact = false }: {
  title: string; description: string; compact?: boolean;
}) {
  return <div className={`empty-state${compact ? " compact" : ""}`}>
    <div className="empty-icon"><ImageIcon size={20} /></div>
    <strong>{title}</strong><span>{description}</span>
  </div>;
}

function SectionHeading({ title, subtitle, tag }: {
  title: string; subtitle: string; tag?: string;
}) {
  return <div className="section-heading">
    <div><h3>{title}</h3><p>{subtitle}</p></div>
    {tag && <span className="section-tag">{tag}</span>}
  </div>;
}

function DataMetric({ label, value, detail, icon: Icon, tone = "blue" }: {
  label: string; value: string; detail: string; icon: ElementType; tone?: "blue" | "teal" | "graphite" | "amber";
}) {
  return <article className={`data-metric tone-${tone}`}>
    <div className="data-metric-icon"><Icon size={18} /></div>
    <div><span>{label}</span><strong>{value}</strong><small>{detail}</small></div>
  </article>;
}

function SignalBar({ value, label, color = FIXED }: {
  value: number | null; label: string; color?: string;
}) {
  const safe = value === null ? 0 : Math.max(0, Math.min(1, value));
  return <div className="signal-bar">
    <div><span>{label}</span><strong>{pct(value)}</strong></div>
    <div className="signal-track"><span style={{ width: `${safe * 100}%`, background: color }} /></div>
  </div>;
}

function ImagePanel({ title, src, status, className = "", children }: {
  title: string; src?: string; status?: string; className?: string; children?: ReactNode;
}) {
  return <section className={`image-panel ${className}`}>
    <div className="image-panel-heading"><strong>{title}</strong>{status && <span>{status}</span>}</div>
    <div className="image-stage">
      {children ?? (src ? <img src={src} alt={title} /> :
        <div className="image-placeholder"><ImageIcon size={30} /><span>Görüntü bekleniyor</span></div>)}
    </div>
  </section>;
}

function MethodControl({ config, onChange, disabled = false }: {
  config: DetectionConfig; onChange: (next: DetectionConfig) => void; disabled?: boolean;
}) {
  const set = (key: keyof DetectionConfig, value: string | number) => onChange({ ...config, [key]: value });
  return <div className="method-control">
    <label><span>Threshold yöntemi</span>
      <select disabled={disabled} value={config.threshold_method} onChange={e => set("threshold_method", e.target.value)}>
        <option>Sabit Threshold</option><option>Otsu Threshold</option>
      </select>
    </label>
    <label><span>Fixed threshold</span>
      <input disabled={disabled || config.threshold_method === "Otsu Threshold"} type="number"
        min={0} max={255} value={config.threshold} onChange={e => set("threshold", Number(e.target.value))} />
    </label>
    <label><span>Gaussian blur</span>
      <select disabled={disabled} value={config.blur_kernel} onChange={e => set("blur_kernel", Number(e.target.value))}>
        {[1, 3, 5, 7, 9, 11, 15, 21, 25, 31, 51].map(k => <option key={k} value={k}>{k} × {k}</option>)}
      </select>
    </label>
    <label><span>Minimum alan</span>
      <input disabled={disabled} type="number" min={0} max={10000} value={config.min_area}
        onChange={e => set("min_area", Number(e.target.value))} />
    </label>
  </div>;
}

function JobStatus({ job }: { job: JobState }) {
  const title = job.status === "queued" ? "Kuyrukta" : job.status === "running" ? "İşleniyor" :
    job.status === "cancelling" ? "İptal ediliyor" : job.status === "completed" ? "Tamamlandı" :
      job.status === "cancelled" ? "İptal edildi" : "Hata";
  return <span className={`job-status ${job.status}`}><span />{title}</span>;
}

function JobProgress({ job, onCancel }: { job: JobState; onCancel: () => void }) {
  const progress = Math.max(0, Math.min(100, job.progress * 100));
  return <section className="work-panel progress-panel">
    <SectionHeading title="İş durumu" subtitle={job.message ?? "İş çalışıyor."} />
    <div className="progress-head"><span>{fmt(job.processed_frames, 0)} / {fmt(job.total_frames, 0)} kare</span><strong>{progress.toFixed(0)}%</strong></div>
    <div className="progress-track"><span style={{ width: `${progress}%` }} /></div>
    <div className="progress-meta"><JobStatus job={job} /><span>{job.current_method ?? "Frame Differencing"}</span>
      {job.status === "running" && <button className="text-action danger" onClick={onCancel}><Square size={14} /> İptal et</button>}
    </div>
  </section>;
}

export function OverviewPage() {
  const { data, loading, error } = useResults();
  const finalRows = rowsOnly(data?.final_results ?? []);
  const fixedRows = finalRows.filter(row => row.algorithm === "Sabit Threshold");
  const otsuRows = finalRows.filter(row => row.algorithm === "Otsu Threshold");
  const fixedMacro = data?.final_results.find(row => row.sequence === "MACRO_AVERAGE" && row.algorithm === "Sabit Threshold");
  const otsuMacro = data?.final_results.find(row => row.sequence === "MACRO_AVERAGE" && row.algorithm === "Otsu Threshold");
  const chartData = fixedRows.map(row => {
    const otsu = otsuRows.find(item => item.sequence === row.sequence);
    return { sequence: row.sequence, fixed: number(row.f1), otsu: number(otsu?.f1) };
  });
  const totalFrames = fixedRows.reduce((sum, row) => sum + (number(row.processed_frames) ?? 0), 0);
  return <div className="page-stack">
    {error && <ErrorBanner>{error}</ErrorBanner>}
    <section className="overview-hero">
      <div className="overview-copy">
        <span className="overline">SUDENAZ · GÖRÜNTÜ İŞLEME</span>
        <h2>Hareket Algılayan Güvenlik Kamerası</h2>
        <p>Grayscale, Gaussian blur ve mutlak kare farkı üzerinden sabit veya Otsu eşikleme ile hareket bölgelerini ayrıştırın.</p>
        <div className="hero-actions"><a className="primary-action" href="/canli-kamera"><Camera size={16} /> Canlı kamera</a><a className="secondary-action" href="/performans"><BarChart3 size={16} /> Deneyleri incele</a></div>
      </div>
      <div className="signal-visual" aria-hidden="true">
        <div className="signal-grid" />
        <div className="signal-frame frame-a"><span>G<sub>t-1</sub></span></div>
        <div className="signal-diff"><Waves size={23} /><span>absdiff</span></div>
        <div className="signal-frame frame-b"><span>G<sub>t</sub></span></div>
        <div className="signal-result"><Target size={20} /><span>Hareket maskesi</span></div>
      </div>
    </section>
    <div className="metric-ribbon">
      <DataMetric label="Sabit macro F1" value={loading ? "—" : pct(fixedMacro?.f1)} detail={`${fixedRows.length} final sekans`} icon={Gauge} />
      <DataMetric label="Otsu macro F1" value={loading ? "—" : pct(otsuMacro?.f1)} detail="Aynı sekanslar" icon={Waves} tone="teal" />
      <DataMetric label="İşlenen kare" value={loading ? "—" : fmt(totalFrames, 0)} detail="Sabit sonuç kaydı" icon={FileVideo2} tone="graphite" />
      <DataMetric label="Final sekans" value={loading ? "—" : String(fixedRows.length)} detail="CDnet 2014" icon={ShieldCheck} tone="amber" />
    </div>
    <div className="overview-grid">
      <section className="work-panel comparison-panel">
        <SectionHeading title="Yöntem karşılaştırması" subtitle="Sekans bazında gerçek F1 sonuçları" tag="CDNET 2014" />
        {chartData.length ? <div className="chart-height"><ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} margin={{ top: 8, right: 8, left: -18, bottom: 30 }}>
            <CartesianGrid vertical={false} stroke="#edf1f6" />
            <XAxis dataKey="sequence" interval={0} angle={-18} textAnchor="end" tick={{ fontSize: 10, fill: "#6b778a" }} />
            <YAxis domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} tick={{ fontSize: 10, fill: "#6b778a" }} />
            <Tooltip formatter={(v: number) => pct(v)} />
            <Legend />
            <Bar name="Sabit Threshold" dataKey="fixed" fill={FIXED} radius={[5, 5, 0, 0]} barSize={18} />
            <Bar name="Otsu Threshold" dataKey="otsu" fill={OTSU} radius={[5, 5, 0, 0]} barSize={18} />
          </BarChart>
        </ResponsiveContainer></div> : <EmptyState title="Sonuç yok" description="Final CSV okunamadı." />}
      </section>
      <section className="work-panel macro-panel">
        <SectionHeading title="Macro average" subtitle="Sekansların eşit ağırlıklı ortalaması" />
        <div className="macro-columns">
          <div><span>SABİT</span><strong>{pct(fixedMacro?.f1)}</strong><small>F1 Score</small></div>
          <div><span>OTSU</span><strong>{pct(otsuMacro?.f1)}</strong><small>F1 Score</small></div>
        </div>
        <SignalBar value={number(fixedMacro?.precision)} label="Precision" color={FIXED} />
        <SignalBar value={number(fixedMacro?.recall)} label="Recall" color={FIXED} />
        <SignalBar value={number(otsuMacro?.precision)} label="Otsu Precision" color={OTSU} />
        <SignalBar value={number(otsuMacro?.recall)} label="Otsu Recall" color={OTSU} />
      </section>
    </div>
    <section className="work-panel sequence-strip">
      <SectionHeading title="Final sekanslar" subtitle="Yedi CDnet sekansı · orijinal sonuçlar ve ek highway ölçümü" tag="FINAL" />
      <div className="sequence-cards">
        {fixedRows.map(row => {
          const otsu = otsuRows.find(item => item.sequence === row.sequence);
          return <article key={row.sequence}><div><span>{row.sequence}</span><small>{fmt(row.processed_frames, 0)} kare</small></div><div className="sequence-score"><strong>{pct(row.f1)}</strong><small>Sabit F1</small></div><div className="sequence-score teal"><strong>{pct(otsu?.f1)}</strong><small>Otsu F1</small></div></article>;
        })}
      </div>
    </section>
  </div>;
}

export function LivePage() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const sessionRef = useRef<string | null>(null);
  const timerRef = useRef<number | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const recordingChunksRef = useRef<BlobPart[]>([]);
  const motionActiveRef = useRef(false);
  const [motionEvents, setMotionEvents] = useState<Array<{ id: string; at: string; detections: number; snapshot?: string }>>(() => {
    try { return JSON.parse(localStorage.getItem("sudenaz-motion-events") ?? "[]"); }
    catch { return []; }
  });
  const [notificationsEnabled, setNotificationsEnabled] = useState(() =>
    typeof Notification !== "undefined" && Notification.permission === "granted",
  );
  const [recording, setRecording] = useState(false);
  const [recordingUrl, setRecordingUrl] = useState("");
  const [config, setConfig] = useState<DetectionConfig>(loadDetectionConfig);
  const [running, setRunning] = useState(false);
  const [status, setStatus] = useState("Kamera kapalı");
  const [error, setError] = useState("");
  const [frame, setFrame] = useState<LiveFrame | null>(null);

  const stop = useCallback(async () => {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    timerRef.current = null;
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
    recorderRef.current = null;
    socketRef.current?.close(); socketRef.current = null;
    streamRef.current?.getTracks().forEach(track => track.stop()); streamRef.current = null;
    if (videoRef.current) videoRef.current.srcObject = null;
    const id = sessionRef.current; sessionRef.current = null;
    motionActiveRef.current = false;
    setRunning(false); setFrame(null); setStatus("Kamera kapalı");
    if (id) try { await stopLiveSession(id); } catch { /* oturum zaten kapanmış olabilir */ }
  }, []);

  useEffect(() => {
    const active = (frame?.detections ?? 0) > 0;
    if (active && !motionActiveRef.current && frame?.annotated) {
      const event = {
        id: `${Date.now()}-${Math.random().toString(16).slice(2, 8)}`,
        at: new Date().toISOString(), detections: frame.detections ?? 0,
        snapshot: frame.annotated,
      };
      setMotionEvents(previous => {
        const next = [event, ...previous].slice(0, 12);
        try { localStorage.setItem("sudenaz-motion-events", JSON.stringify(next.map(({ id, at, detections }) => ({ id, at, detections })))); }
        catch { /* Keep metadata in memory if browser storage is unavailable. */ }
        return next;
      });
      if (typeof Notification !== "undefined" && Notification.permission === "granted") {
        new Notification("Hareket algılandı", { body: `${event.detections} hareket bölgesi tespit edildi.` });
      }
    }
    motionActiveRef.current = active;
  }, [frame]);

  useEffect(() => () => {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
    socketRef.current?.close(); streamRef.current?.getTracks().forEach(track => track.stop());
    if (sessionRef.current) void stopLiveSession(sessionRef.current).catch(() => undefined);
  }, []);
  useEffect(() => () => { if (recordingUrl) URL.revokeObjectURL(recordingUrl); }, [recordingUrl]);

  const start = async () => {
    setError(""); setStatus("Kamera izni bekleniyor");
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error("Bu tarayıcıda kamera API'si yok.");
      const media = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 960 }, height: { ideal: 540 }, facingMode: "environment" }, audio: false });
      streamRef.current = media;
      if (!videoRef.current) throw new Error("Video görüntü alanı hazır değil.");
      videoRef.current.srcObject = media; await videoRef.current.play();
      const session = await createLiveSession(config); sessionRef.current = session.id;
      const socket = createLiveSocket(session.id, event => {
        if (event.type === "error") { setError(event.message ?? "Canlı akış hatası."); return; }
        setFrame(event);
      }, () => { if (sessionRef.current) setStatus("Akış bağlantısı kapandı"); });
      socketRef.current = socket;
      await new Promise<void>((resolve, reject) => {
        const timeout = window.setTimeout(() => reject(new Error("Backend WebSocket zaman aşımı.")), 7000);
        socket.addEventListener("open", () => { window.clearTimeout(timeout); resolve(); }, { once: true });
        socket.addEventListener("error", () => { window.clearTimeout(timeout); reject(new Error("WebSocket bağlantısı kurulamadı.")); }, { once: true });
      });
      setRunning(true); setStatus("Algılama etkin");
      timerRef.current = window.setInterval(() => {
        const source = videoRef.current; const canvas = canvasRef.current; const ws = socketRef.current;
        if (!source || !canvas || !ws || ws.readyState !== WebSocket.OPEN || ws.bufferedAmount > 250_000 || !source.videoWidth) return;
        const scale = Math.min(1, 720 / source.videoWidth);
        canvas.width = Math.round(source.videoWidth * scale); canvas.height = Math.round(source.videoHeight * scale);
        const context = canvas.getContext("2d"); if (!context) return;
        context.drawImage(source, 0, 0, canvas.width, canvas.height);
        ws.send(JSON.stringify({ frame: canvas.toDataURL("image/jpeg", 0.72) }));
      }, 120);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Kamera başlatılamadı.");
      await stop();
    }
  };

  const applyConfig = async () => {
    if (!sessionRef.current) return;
    setError("");
    try { await updateLiveConfig(sessionRef.current, config); setStatus("Parametreler uygulandı"); }
    catch (err) { setError(err instanceof Error ? err.message : "Ayarlar uygulanamadı."); }
  };

  const enableNotifications = async () => {
    if (typeof Notification === "undefined") { setError("Bu tarayıcı bildirimleri desteklemiyor."); return; }
    const permission = await Notification.requestPermission();
    setNotificationsEnabled(permission === "granted");
    if (permission !== "granted") setError("Hareket bildirimi için tarayıcı izni verilmedi.");
  };

  const startRecording = () => {
    const stream = streamRef.current;
    if (!stream) return;
    if (typeof MediaRecorder === "undefined") { setError("Bu tarayıcı yerel video kaydını desteklemiyor."); return; }
    const mimeType = ["video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"]
      .find(type => MediaRecorder.isTypeSupported(type));
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    recordingChunksRef.current = [];
    recorder.ondataavailable = event => { if (event.data.size) recordingChunksRef.current.push(event.data); };
    recorder.onstop = () => {
      const blob = new Blob(recordingChunksRef.current, { type: recorder.mimeType || "video/webm" });
      recordingChunksRef.current = [];
      if (blob.size) {
        setRecordingUrl(previous => { if (previous) URL.revokeObjectURL(previous); return URL.createObjectURL(blob); });
      }
      setRecording(false);
    };
    recorder.start(500);
    recorderRef.current = recorder;
    setRecording(true);
  };

  const stopRecording = () => {
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
    recorderRef.current = null;
  };

  return <div className="page-stack">
    {error && <ErrorBanner>{error}</ErrorBanner>}
    <section className="live-command">
      <div><span className={`live-indicator${running ? " active" : ""}`} /><div><strong>{status}</strong><small>{running ? "Tarayıcı kamerası yerel backend'e aktarılıyor" : "Gerçek kamera izni yalnızca başlatıldığında istenir"}</small></div></div>
      <div className="live-command-actions"><span className="method-chip">{config.threshold_method}</span>
        {running ? <button className="danger-action" onClick={() => void stop()}><Square size={15} /> Durdur</button> :
          <button className="primary-action" onClick={() => void start()}><Camera size={16} /> Kamerayı başlat</button>}
      </div>
    </section>
    <div className="live-workbench">
      <section className="work-panel camera-workspace">
        <SectionHeading title="Görüntü çalışma alanı" subtitle="Orijinal, ön işleme, fark maskesi ve tespit sonucu" tag={running ? "CANLI" : "BEKLEME"} />
        <div className="camera-grid">
          <ImagePanel title="Orijinal" status={running ? "GERÇEK KAMERA" : "KAYNAK YOK"} className="camera-main">
            <video ref={videoRef} className={`video-preview${running ? "" : " is-hidden"}`} muted playsInline />
            {!running && <div className="camera-empty"><Camera size={34} /><strong>Kamera bağlantısı bekleniyor</strong><span>Başlat düğmesi gerçek tarayıcı kamerasını ister.</span></div>}
          </ImagePanel>
          <ImagePanel title="Grayscale / Blur" src={imageUrl(frame?.gray)} status="ÖN İŞLEME" />
          <ImagePanel title="Difference / Threshold" src={imageUrl(frame?.mask)} status="MASKE" />
          <ImagePanel title="Hareket sonucu" src={imageUrl(frame?.annotated)} status={frame ? `${frame.detections ?? 0} BÖLGE` : "BEKLEME"} />
        </div>
      </section>
      <aside className="live-sidebar">
        <section className="work-panel live-control-panel"><SectionHeading title="Algılama kontrolü" subtitle="Eşikler, bildirim ve yerel kayıt" /><MethodControl config={config} onChange={setConfig} disabled={!running} /><button className="primary-action full" disabled={!running} onClick={() => void applyConfig()}><Check size={15} /> Ayarları uygula</button><button className={recording ? "danger-action full" : "secondary-action full"} disabled={!running} onClick={() => recording ? stopRecording() : startRecording()}><Square size={14} />{recording ? "Kaydı bitir" : "Video kaydını başlat"}</button>{recordingUrl && <a className="recording-download" href={recordingUrl} download={`kamera-kaydi-${new Date().toISOString().replaceAll(":", "-")}.webm`}><Download size={14} /> Son kaydı indir</a>}</section>
        <section className="work-panel live-readout"><SectionHeading title="Anlık ölçüm" subtitle="Gerçek akış değerleri" /><div><span>FPS</span><strong>{frame?.fps ? fmt(frame.fps, 1) : "—"}</strong></div><div><span>İşlem</span><strong>{frame?.processing_ms ? `${fmt(frame.processing_ms, 2)} ms` : "—"}</strong></div><div><span>Bölge</span><strong>{frame ? fmt(frame.detections, 0) : "—"}</strong></div><div><span>Eşik</span><strong>{frame?.threshold_used === null || frame?.threshold_used === undefined ? "—" : fmt(frame.threshold_used, 1)}</strong></div></section>
      </aside>
    </div>
    <section className="work-panel motion-event-panel">
      <div className="motion-event-heading"><SectionHeading title="Hareket olay geçmişi" subtitle="Hareket başlangıçları bu tarayıcıda tutulur; harici servise gönderilmez." tag={`${motionEvents.length} OLAY`} /><button className="secondary-action" onClick={() => void enableNotifications()} disabled={notificationsEnabled}><Bell size={15} />{notificationsEnabled ? "Bildirimler açık" : "Bildirim izni ver"}</button></div>
      {motionEvents.length ? <div className="motion-event-list">{motionEvents.map(event => <article key={event.id}><div><strong>{new Date(event.at).toLocaleString("tr-TR")}</strong><small>{event.detections} hareket bölgesi · olay başlangıcı</small></div>{event.snapshot ? <a className="secondary-action" href={imageUrl(event.snapshot)} download={`hareket-${event.id}.jpg`}><Download size={14} /> Anlık görüntüyü indir</a> : <span className="event-no-snapshot">Önceki oturum</span>}</article>)}</div> : <div className="empty-state compact"><Camera size={20} /><strong>Henüz hareket olayı yok</strong><span>Kamerayı başlatıp sahnede hareket oluşturun.</span></div>}
      {motionEvents.length > 0 && <button className="text-action" onClick={() => { setMotionEvents([]); localStorage.removeItem("sudenaz-motion-events"); }}>Olay geçmişini temizle</button>}
    </section>
    <canvas ref={canvasRef} className="hidden-canvas" />
  </div>;
}

function JobPreview({ preview, mode }: { preview?: PreviewSet | null; mode: "video" | "cdnet" }) {
  if (mode === "video") return <div className="preview-grid"><ImagePanel title="Orijinal kare" src={imageUrl(preview?.original)} /><ImagePanel title="Threshold maskesi" src={imageUrl(preview?.mask)} /><ImagePanel title="Hareket sonucu" src={imageUrl(preview?.annotated)} /></div>;
  return <div className="preview-grid cdnet-grid"><ImagePanel title="Orijinal kare" status={preview?.frame_id ? `KARE ${preview.frame_id}` : undefined} src={imageUrl(preview?.original)} /><ImagePanel title="Ground Truth" status={preview?.gt_status} src={imageUrl(preview?.ground_truth)} /><ImagePanel title="Tahmin maskesi" src={imageUrl(preview?.prediction)} /></div>;
}

export function VideoPage() {
  const [config, setConfig] = useState<DetectionConfig>(loadDetectionConfig);
  const [file, setFile] = useState<File | null>(null);
  const [job, setJob] = useState<JobState | null>(null);
  const [preview, setPreview] = useState<PreviewSet | null>(null);
  const [error, setError] = useState("");
  const previewId = useRef<number | undefined>(undefined);
  useEffect(() => {
    if (!job || terminal.has(job.status)) return;
    let active = true; let timer = 0;
    const poll = async () => {
      try {
        const updated = await getJob(job.id, false, previewId.current);
        if (!active) return;
        setJob(updated);
        if (updated.preview) { setPreview(updated.preview); previewId.current = updated.preview_id; }
        if (!terminal.has(updated.status)) timer = window.setTimeout(poll, 500);
      } catch (err) { if (active) setError(err instanceof Error ? err.message : "İş durumu okunamadı."); }
    };
    timer = window.setTimeout(poll, 300);
    return () => { active = false; window.clearTimeout(timer); };
  }, [job?.id, job?.status]);
  const submit = async () => {
    if (!file) return;
    setError(""); setPreview(null); previewId.current = undefined;
    try { setJob(await uploadVideo(file, config)); }
    catch (err) { setError(err instanceof Error ? err.message : "Video yüklenemedi."); }
  };
  const busy = Boolean(job && !terminal.has(job.status));
  return <div className="page-stack">
    {error && <ErrorBanner>{error}</ErrorBanner>}
    <div className="video-workbench">
      <section className="work-panel upload-workspace">
        <SectionHeading title="Video kaynağı" subtitle="MP4, AVI, MOV, MKV veya WebM · en fazla 512 MB" tag="TÜM KARELER" />
        <label className={`drop-zone${file ? " selected" : ""}`}><input type="file" accept=".mp4,.avi,.mov,.mkv,.webm" disabled={busy} onChange={e => setFile(e.target.files?.[0] ?? null)} /><div className="drop-icon"><FileVideo2 size={28} /></div><strong>{file ? file.name : "Video dosyasını seçin veya bırakın"}</strong><span>{file ? `${(file.size / 1024 / 1024).toFixed(1)} MB · yerel backend'e gönderilecek` : "Dosya tarayıcıdan yüklenir, analiz sonrası geçici kopya silinir."}</span></label>
        <div className="upload-footer"><span><ShieldCheck size={15} /> Kare atlama yok · sıralı işleme</span><button className="primary-action" disabled={!file || busy} onClick={() => void submit()}><Play size={15} /> Analizi başlat</button></div>
      </section>
      <aside className="work-panel video-settings"><SectionHeading title="İşleme ayarları" subtitle="Video işine uygulanır" /><MethodControl config={config} onChange={setConfig} disabled={busy} /></aside>
    </div>
    {job && <JobProgress job={job} onCancel={() => void cancelJob(job.id)} />}
    <section className="work-panel preview-workspace"><SectionHeading title="Analiz önizlemesi" subtitle="İşlenen karelerden gerçek örnekler" /><JobPreview preview={preview} mode="video" /></section>
  </div>;
}

export function SettingsPage() {
  const [config, setConfig] = useState<DetectionConfig>(loadDetectionConfig);
  const [saved, setSaved] = useState(false);
  const save = () => { localStorage.setItem("sudenaz-detection-config", JSON.stringify(config)); setSaved(true); };
  const reset = () => setConfig({ threshold_method: "Sabit Threshold", threshold: 25, blur_kernel: 21, min_area: 600 });
  return <div className="settings-workbench">
    <section className="work-panel settings-main">
      <SectionHeading title="Algılama ayarları" subtitle="Frame Differencer parametreleri" tag="LOCAL SETTINGS" />
      <div className="method-selector">
        <button className={config.threshold_method === "Sabit Threshold" ? "active" : ""} onClick={() => setConfig({ ...config, threshold_method: "Sabit Threshold" })}><Target size={18} /><span><strong>Sabit Threshold</strong><small>Kullanıcı eşik değeri</small></span></button>
        <button className={config.threshold_method === "Otsu Threshold" ? "active" : ""} onClick={() => setConfig({ ...config, threshold_method: "Otsu Threshold" })}><Waves size={18} /><span><strong>Otsu Threshold</strong><small>Kare başına otomatik eşik</small></span></button>
      </div>
      <div className="slider-control"><div><span>Fixed threshold</span><strong>{config.threshold}</strong></div><input type="range" min={0} max={255} value={config.threshold} disabled={config.threshold_method === "Otsu Threshold"} onChange={e => setConfig({ ...config, threshold: Number(e.target.value) })} /><small>Otsu seçiliyken kullanılmaz.</small></div>
      <div className="settings-grid"><label><span>Gaussian Blur kernel</span><select value={config.blur_kernel} onChange={e => setConfig({ ...config, blur_kernel: Number(e.target.value) })}>{[1, 3, 5, 7, 9, 11, 15, 21, 25, 31, 51].map(k => <option key={k} value={k}>{k} × {k}</option>)}</select></label><label><span>Minimum contour alanı</span><input type="number" min={0} max={10000} value={config.min_area} onChange={e => setConfig({ ...config, min_area: Number(e.target.value) })} /></label></div>
      <div className="settings-actions"><button className="secondary-action" onClick={reset}><RotateCcw size={15} /> Varsayılana dön</button><button className="primary-action" onClick={save}><Check size={15} /> Ayarları kaydet</button>{saved && <span className="saved-note"><CheckCircle2 size={15} /> Kaydedildi</span>}</div>
    </section>
    <aside className="work-panel parameter-notes"><SectionHeading title="Parametre notları" subtitle="Gerçek davranışa göre açıklama" /><div className="parameter-note"><span>01</span><div><strong>Threshold</strong><p>Fixed modda kullanıcı değeri doğrudan uygulanır. Otsu modunda fark histogramından kare başına eşik seçilir.</p></div></div><div className="parameter-note"><span>02</span><div><strong>Blur kernel</strong><p>Tek pozitif kernel boyutu; gürültüyü azaltırken kenar detayını yumuşatır.</p></div></div><div className="parameter-note"><span>03</span><div><strong>Minimum alan</strong><p>Küçük konturların hareket adayı olarak kabul edilmesini önler.</p></div></div></aside>
  </div>;
}

export function ExperimentsPage() {
  const [config, setConfig] = useState<DetectionConfig>(loadDetectionConfig);
  const [sequences, setSequences] = useState<SequenceInfo[]>([]);
  const [selected, setSelected] = useState<string[]>(finalNames);
  const [methods, setMethods] = useState<string[]>(["Sabit Threshold", "Otsu Threshold"]);
  const [job, setJob] = useState<JobState | null>(null);
  const [preview, setPreview] = useState<PreviewSet | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const previewId = useRef<number | undefined>(undefined);
  useEffect(() => { getSequences().then(value => { setSequences(value.sequences); setSelected(value.sequences.filter(s => s.available).map(s => s.name)); }).catch(err => setError(err instanceof Error ? err.message : "Sekanslar okunamadı.")).finally(() => setLoading(false)); }, []);
  useEffect(() => {
    if (!job || terminal.has(job.status)) return;
    let active = true; let timer = 0;
    const poll = async () => {
      try {
        const updated = await getJob(job.id, true, previewId.current);
        if (!active) return;
        setJob(updated);
        if (updated.preview) { setPreview(updated.preview); previewId.current = updated.preview_id; }
        if (!terminal.has(updated.status)) timer = window.setTimeout(poll, 500);
      } catch (err) { if (active) setError(err instanceof Error ? err.message : "Deney durumu okunamadı."); }
    };
    timer = window.setTimeout(poll, 300);
    return () => { active = false; window.clearTimeout(timer); };
  }, [job?.id, job?.status]);
  const start = async () => {
    setError(""); setPreview(null); previewId.current = undefined;
    try { setJob(await createExperiment(selected, methods, config)); }
    catch (err) { setError(err instanceof Error ? err.message : "Deney başlatılamadı."); }
  };
  const busy = Boolean(job && !terminal.has(job.status));
  return <div className="page-stack">
    {error && <ErrorBanner>{error}</ErrorBanner>}
    <div className="experiment-workbench">
      <aside className="experiment-controls">
        <section className="work-panel sequence-panel"><SectionHeading title="Final sekanslar" subtitle="Yedi CDnet sekansı; highway da sonuçlara eklendi." tag={`${selected.length}/7`} /><div className="sequence-list">{loading ? <div className="loading-inline"><LoaderCircle className="spin" size={16} /> Sekanslar yükleniyor</div> : sequences.map(sequence => <label key={sequence.name} className={`sequence-row${selected.includes(sequence.name) ? " selected" : ""}`}><input type="checkbox" checked={selected.includes(sequence.name)} disabled={!sequence.available || busy} onChange={() => setSelected(current => current.includes(sequence.name) ? current.filter(x => x !== sequence.name) : [...current, sequence.name])} /><span><strong>{sequence.name}</strong><small>{sequence.available ? `${fmt(sequence.input_frames, 0)} giriş · ROI ${sequence.temporal_roi?.join("–")}` : "Veri bulunamadı"}</small></span><em>{sequence.available ? "HAZIR" : "YOK"}</em></label>)}</div><div className="sequence-actions"><button onClick={() => setSelected(sequences.filter(s => s.available).map(s => s.name))}>Tümünü seç</button><button onClick={() => setSelected([])}>Temizle</button></div></section>
        <section className="work-panel method-panel"><SectionHeading title="Yöntemler" subtitle="Aynı karelerde karşılaştır." /><div className="method-toggle">{["Sabit Threshold", "Otsu Threshold"].map(method => <label key={method}><input type="checkbox" checked={methods.includes(method)} disabled={busy} onChange={() => setMethods(current => current.includes(method) ? current.filter(x => x !== method) : [...current, method])} /><span><strong>{method}</strong><small>{method === "Sabit Threshold" ? "Kullanıcı eşik değeri" : "Histogramdan otomatik eşik"}</small></span></label>)}</div></section>
        <section className="work-panel experiment-config"><SectionHeading title="Deney parametreleri" subtitle="İki yöntem için ortak ayar" /><MethodControl config={config} onChange={setConfig} disabled={busy} /><button className="primary-action full" disabled={!selected.length || !methods.length || busy} onClick={() => void start()}><Play size={15} /> Deneyi başlat</button></section>
      </aside>
      <div className="experiment-output">
        {job && <JobProgress job={job} onCancel={() => void cancelJob(job.id)} />}
        <section className="work-panel experiment-preview"><SectionHeading title="Kare karşılaştırması" subtitle="Orijinal, Ground Truth ve tahmin" /><JobPreview preview={preview} mode="cdnet" /></section>
        {job?.status === "completed" && job.results?.length ? <section className="work-panel experiment-results"><SectionHeading title="Bu çalışmanın sonuçları" subtitle="Bu deneyin ölçümleri · kayıtlı final CSV’den ayrı" tag="TAMAMLANDI" /><div className="experiment-results-intro"><span className="experiment-results-icon"><Activity size={16} /></span><p><strong>{job.results.length} sonuç satırı</strong><span>Yöntemlerin başarımı aynı sekans ve değerlendirme ölçütleriyle karşılaştırılır.</span></p></div><div className="table-scroll"><table className="experiment-results-table"><thead><tr><th>Sekans</th><th>Yöntem</th><th>Precision</th><th>Recall</th><th>F1</th><th>IoU</th></tr></thead><tbody>{job.results.map((row, index) => <tr key={index}><td><strong className="experiment-sequence-name">{row.sequence}</strong></td><td><span className={`method-token ${row.algorithm === "Otsu Threshold" ? "otsu" : "fixed"}`}>{row.algorithm === "Otsu Threshold" ? "Otsu Threshold" : "Sabit Threshold"}</span></td><td>{pct(row.precision)}</td><td>{pct(row.recall)}</td><td className="experiment-f1">{pct(row.f1)}</td><td>{pct(row.iou)}</td></tr>)}</tbody></table></div><div className="experiment-metric-note"><strong>Metrikler:</strong> Precision doğru pozitif tahminleri, Recall yakalanan gerçek hareketi, F1 ikisinin dengesini, IoU ise tahmin ve Ground Truth alanlarının örtüşmesini gösterir.</div></section> : null}
      </div>
    </div>
  </div>;
}

type SortKey = "sequence" | "algorithm" | "precision" | "recall" | "f1" | "iou" | "fpr" | "fnr" | "pwc_percent";

function ResultsTable({ rows }: { rows: Record<string, string>[] }) {
  const [query, setQuery] = useState("");
  const [method, setMethod] = useState("Tümü");
  const [sort, setSort] = useState<SortKey>("sequence");
  const [direction, setDirection] = useState<1 | -1>(1);
  const filtered = useMemo(() => rows.filter(row =>
    (method === "Tümü" || row.algorithm === method) &&
    row.sequence.toLowerCase().includes(query.toLowerCase())
  ).sort((a, b) => {
    const av = a[sort] ?? ""; const bv = b[sort] ?? "";
    const an = number(av); const bn = number(bv);
    const compare = an !== null && bn !== null ? an - bn : av.localeCompare(bv, "tr");
    return compare * direction;
  }), [rows, query, method, sort, direction]);
  const exportCsv = () => {
    const header = ["sequence", "algorithm", "precision", "recall", "f1", "iou", "fpr", "fnr", "pwc_percent"];
    const lines = [header.join(","), ...filtered.map(row => header.map(key => `"${String(row[key] ?? "").replaceAll('"', '""')}"`).join(","))];
    const url = URL.createObjectURL(new Blob(["\ufeff" + lines.join("\n")], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a"); link.href = url; link.download = "sudenaz_sonuclar.csv"; link.click(); URL.revokeObjectURL(url);
  };
  const toggleSort = (key: SortKey) => {
    if (sort === key) setDirection(current => current === 1 ? -1 : 1);
    else { setSort(key); setDirection(1); }
  };
  const columns: Array<[SortKey, string]> = [
    ["sequence", "Sekans"], ["algorithm", "Yöntem"], ["precision", "Precision"], ["recall", "Recall"],
    ["f1", "F1"], ["iou", "IoU"], ["fpr", "FPR"], ["fnr", "FNR"], ["pwc_percent", "PWC"],
  ];
  return <section className="work-panel result-table-panel">
    <SectionHeading title="Sekans sonuçları" subtitle="Gerçek evaluator çıktıları · filtrele, sırala ve CSV’ye aktar" />
    <div className="table-tools"><label><Search size={15} /><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Sekans ara..." /></label><label><Filter size={15} /><select value={method} onChange={e => setMethod(e.target.value)}><option>Tümü</option><option>Sabit Threshold</option><option>Otsu Threshold</option></select></label><button className="secondary-action" onClick={exportCsv}><Download size={15} /> CSV indir</button></div>
    <div className="table-scroll"><table className="analysis-table"><thead><tr>{columns.map(([key, label]) => <th key={key}><button onClick={() => toggleSort(key)}>{label}<ChevronDown size={12} /></button></th>)}</tr></thead><tbody>{filtered.map((row, index) => <tr key={`${row.sequence}-${row.algorithm}-${index}`}><td><strong>{row.sequence}</strong></td><td><span className={`method-token ${row.algorithm === "Otsu Threshold" ? "otsu" : "fixed"}`}>{row.algorithm === "Otsu Threshold" ? "Otsu" : "Sabit"}</span></td><td>{pct(row.precision)}</td><td>{pct(row.recall)}</td><td className="score-cell">{pct(row.f1)}</td><td>{pct(row.iou)}</td><td>{pct(row.fpr)}</td><td>{pct(row.fnr)}</td><td>{percentValue(row.pwc_percent)}</td></tr>)}</tbody></table></div>
  </section>;
}

export function PerformancePage() {
  const { data, loading, error } = useResults();
  const [source, setSource] = useState<"final" | "web">("final");
  const raw = source === "final" ? data?.final_results ?? [] : data?.web_experiments ?? [];
  const rows = rowsOnly(raw);
  const fixed = rows.filter(row => row.algorithm === "Sabit Threshold");
  const otsu = rows.filter(row => row.algorithm === "Otsu Threshold");
  const macro = raw.find(row => row.sequence === "MACRO_AVERAGE" && row.algorithm === "Sabit Threshold");
  const otsuMacro = raw.find(row => row.sequence === "MACRO_AVERAGE" && row.algorithm === "Otsu Threshold");
  const comparison = fixed.map(row => {
    const o = otsu.find(item => item.sequence === row.sequence);
    return {
      sequence: row.sequence,
      fixedF1: number(row.f1), otsuF1: number(o?.f1),
      fixedIoU: number(row.iou), otsuIoU: number(o?.iou),
      fixedPrecision: number(row.precision), fixedRecall: number(row.recall),
      otsuPrecision: number(o?.precision), otsuRecall: number(o?.recall),
      fixedFpr: number(row.fpr), fixedFnr: number(row.fnr),
      otsuFpr: number(o?.fpr), otsuFnr: number(o?.fnr),
    };
  });
  const fixedScatter = fixed.map(row => ({ sequence: row.sequence, precision: number(row.precision), recall: number(row.recall) }));
  const otsuScatter = otsu.map(row => ({ sequence: row.sequence, precision: number(row.precision), recall: number(row.recall) }));
  return <div className="page-stack">
    {error && <ErrorBanner>{error}</ErrorBanner>}
    <section className="work-panel source-band"><div><span className="overline">VERİ KAYNAĞI</span><h3>{source === "final" ? "Mevcut final sonuçları" : "Yeni web deneyi sonuçları"}</h3><p>{source === "final" ? "cdnet_final_results.csv · salt okunur" : "webapp/storage/cdnet_web_results.csv · ayrı sonuç kaynağı"}</p></div><div className="source-switch"><button className={source === "final" ? "active" : ""} onClick={() => setSource("final")}>Final CSV</button><button className={source === "web" ? "active" : ""} onClick={() => setSource("web")}>Web deneyi</button></div></section>
    <div className="metric-ribbon">
      <DataMetric label="Sabit Precision" value={loading ? "—" : pct(macro?.precision)} detail="Macro average" icon={Target} />
      <DataMetric label="Sabit Recall" value={loading ? "—" : pct(macro?.recall)} detail="Macro average" icon={ScanLine} tone="teal" />
      <DataMetric label="Sabit F1" value={loading ? "—" : pct(macro?.f1)} detail="Macro average" icon={Gauge} tone="graphite" />
      <DataMetric label="Otsu F1" value={loading ? "—" : pct(otsuMacro?.f1)} detail="Macro average" icon={Waves} tone="amber" />
    </div>
    <div className="performance-grid">
      <section className="work-panel"><SectionHeading title="F1 ve IoU karşılaştırması" subtitle="Sekans bazında Sabit ve Otsu" /><div className="chart-height">{comparison.length ? <ResponsiveContainer width="100%" height="100%"><BarChart data={comparison} margin={{ top: 8, right: 8, left: -18, bottom: 30 }}><CartesianGrid vertical={false} stroke="#edf1f6" /><XAxis dataKey="sequence" interval={0} angle={-18} textAnchor="end" tick={{ fontSize: 10 }} /><YAxis domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} /><Tooltip formatter={(v: number) => pct(v)} /><Legend /><Bar name="Sabit F1" dataKey="fixedF1" fill={FIXED} radius={[4, 4, 0, 0]} /><Bar name="Sabit IoU" dataKey="fixedIoU" fill="#92add2" radius={[4, 4, 0, 0]} /><Bar name="Otsu F1" dataKey="otsuF1" fill={OTSU} radius={[4, 4, 0, 0]} /><Bar name="Otsu IoU" dataKey="otsuIoU" fill="#78d0ce" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer> : <EmptyState title="Veri yok" description="Bu kaynakta sekans sonucu bulunmuyor." />}</div></section>
      <section className="work-panel"><SectionHeading title="Precision–Recall ilişkisi" subtitle="Her nokta bir sekans/yöntem sonucu" /><div className="chart-height">{fixedScatter.length || otsuScatter.length ? <ResponsiveContainer width="100%" height="100%"><ScatterChart margin={{ top: 10, right: 20, left: -10, bottom: 10 }}><CartesianGrid stroke="#edf1f6" /><XAxis type="number" dataKey="precision" domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} name="Precision" /><YAxis type="number" dataKey="recall" domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} name="Recall" /><Tooltip cursor={{ strokeDasharray: "3 3" }} formatter={(v: number) => pct(v)} /><Legend /><Scatter name="Sabit Threshold" data={fixedScatter} fill={FIXED} /><Scatter name="Otsu Threshold" data={otsuScatter} fill={OTSU} /></ScatterChart></ResponsiveContainer> : <EmptyState title="Veri yok" description="Bu kaynakta sekans sonucu bulunmuyor." />}</div></section>
      <section className="work-panel"><SectionHeading title="Hata oranları" subtitle="FPR ve FNR · düşük değer tercih edilir" /><div className="chart-height">{comparison.length ? <ResponsiveContainer width="100%" height="100%"><BarChart data={comparison} margin={{ top: 8, right: 8, left: -18, bottom: 30 }}><CartesianGrid vertical={false} stroke="#edf1f6" /><XAxis dataKey="sequence" interval={0} angle={-18} textAnchor="end" tick={{ fontSize: 10 }} /><YAxis domain={[0, 1]} tickFormatter={(v) => `${Math.round(v * 100)}%`} /><Tooltip formatter={(v: number) => pct(v)} /><Legend /><Bar name="Sabit FPR" dataKey="fixedFpr" fill="#7d95b8" /><Bar name="Sabit FNR" dataKey="fixedFnr" fill="#c4d2e5" /><Bar name="Otsu FPR" dataKey="otsuFpr" fill="#00a6a6" /><Bar name="Otsu FNR" dataKey="otsuFnr" fill="#85d3d1" /></BarChart></ResponsiveContainer> : <EmptyState title="Veri yok" description="Bu kaynakta sekans sonucu bulunmuyor." />}</div></section>
      <section className="work-panel"><SectionHeading title="İşlem süresi" subtitle="Algorithm processing ms / frame" /><div className="chart-height">{rows.length ? <ResponsiveContainer width="100%" height="100%"><AreaChart data={rows} margin={{ top: 8, right: 8, left: -10, bottom: 30 }}><CartesianGrid stroke="#edf1f6" /><XAxis dataKey="sequence" interval={0} angle={-18} textAnchor="end" tick={{ fontSize: 10 }} /><YAxis tick={{ fontSize: 10 }} /><Tooltip /><Area type="monotone" dataKey="processing_ms_per_frame" name="ms/kare" stroke={FIXED} fill="#dce9fa" /></AreaChart></ResponsiveContainer> : <EmptyState title="Veri yok" description="Bu kaynakta işlem süresi bulunmuyor." />}</div></section>
    </div>
    {rows.length ? <ResultsTable rows={rows} /> : <EmptyState title="Sonuç tablosu boş" description="Bu kaynakta gerçek ölçüm bulunmuyor." />}
  </div>;
}

export function MethodologyPage() {
  const steps = [
    ["01", "BGR kare", "Kamera veya video kaynağından kare alınır."],
    ["02", "Grayscale", "Renk kanalları tek yoğunluk görüntüsüne dönüştürülür."],
    ["03", "Gaussian Blur", "Gürültüyü azaltmak için kernel uygulanır."],
    ["04", "Frame Difference", "Önceki ve güncel bulanık kare absdiff ile karşılaştırılır."],
    ["05", "Threshold", "Sabit veya Otsu yöntemi ikili maske üretir."],
    ["06", "Morphology", "Dilation ve closing maskeyi temizler."],
    ["07", "Contours", "Dış konturlar ve minimum alan filtresi uygulanır."],
    ["08", "Bounding boxes", "Kalan hareket bölgeleri kutulanır."],
  ];
  return <div className="page-stack">
    <section className="methodology-hero"><div><span className="overline">GERÇEK UYGULAMA AKIŞI</span><h2>Ardışık kare farkı ile hareket algılama</h2><p>İlk kare referans tutulur. Sonraki karelerde güncel ve önceki bulanık gri görüntü arasındaki mutlak fark hesaplanır.</p></div><div className="method-stamp"><ScanLine size={22} /><span>FRAME<br />DIFFERENCING</span></div></section>
    <section className="work-panel pipeline-workspace"><SectionHeading title="İşlem hattı" subtitle="Mevcut frame_differencing.py davranışı" /><div className="pipeline-line">{steps.map(([id, title, text]) => <article key={id}><span>{id}</span><strong>{title}</strong><p>{text}</p></article>)}</div></section>
    <div className="method-comparison"><section className="work-panel"><div className="method-icon fixed"><Target size={20} /></div><h3>Sabit Threshold</h3><p>0–255 aralığında kullanıcı eşik değerini doğrudan uygular. Aynı sahnede tekrar üretilebilir ve açıklanabilir bir temel yöntemdir.</p><div className="formula">{"M(x,y) = D(x,y) > T ? 255 : 0"}</div></section><section className="work-panel"><div className="method-icon otsu"><Waves size={20} /></div><h3>Otsu Threshold</h3><p>Fark görüntüsünün histogramından kare başına otomatik eşik seçer. Histogram iki sınıfa ayrışmıyorsa sonuç güvenilir olmayabilir.</p><div className="formula">T = arg max σ²B(k)</div></section><section className="work-panel"><div className="method-icon graphite"><Clock3 size={20} /></div><h3>İlk kare davranışı</h3><p>İlk kare referans olarak tutulur; fark ve hareket maskesi üretmez. İkinci kareden itibaren ardışık fark hesaplanır.</p><div className="formula">Gâ‚ → referans · G₂ → absdiff</div></section></div>
  </div>;
}

export function SourcesPage() {
  const sources = [
    ["CDnet 2014", "Change detection benchmark dataset", "https://changedetection.net/", "DATASET"],
    ["OpenCV Thresholding", "Image thresholding documentation", "https://docs.opencv.org/4.x/d7/d4d/tutorial_py_thresholding.html", "DOCS"],
    ["OpenCV Filtering", "Gaussian smoothing documentation", "https://docs.opencv.org/4.x/d4/d13/tutorial_py_filtering.html", "DOCS"],
    ["OpenCV Morphology", "Morphological transformations", "https://docs.opencv.org/4.x/d9/d61/tutorial_py_morphological_ops.html", "DOCS"],
    ["OpenCV Contours", "Contour features", "https://docs.opencv.org/4.x/dd/d49/tutorial_py_contour_features.html", "DOCS"],
  ];
  return <div className="page-stack">
    <section className="sources-hero"><div><span className="overline">REFERANS KÜMESİ</span><h2>Yöntem, veri seti ve OpenCV belgeleri</h2><p>Kaynaklar, uygulanan algoritma adımlarını ve değerlendirme protokolünü doğrular.</p></div><div className="source-stamp"><ArrowUpRight size={26} /></div></section>
    <section className="work-panel source-grid">{sources.map(([title, description, url, type]) => <a key={title} href={url} target="_blank" rel="noreferrer"><span>{type}</span><div><strong>{title}</strong><p>{description}</p></div><ExternalLink size={17} /></a>)}</section>
  </div>;
}

