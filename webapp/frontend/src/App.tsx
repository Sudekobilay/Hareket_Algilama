import { lazy, Suspense, useEffect, useState } from "react";
import { NavLink, Outlet, Route, Routes, useLocation } from "react-router-dom";
import {
  Activity, BarChart3, BookOpenText, Camera, ChevronRight, FileVideo2,
  LayoutDashboard, Library, ScanLine, Settings2, ShieldCheck,
} from "lucide-react";
import { getHealth } from "./api";

const OverviewPage = lazy(() => import("./pages").then(m => ({ default: m.OverviewPage })));
const LivePage = lazy(() => import("./pages").then(m => ({ default: m.LivePage })));
const VideoPage = lazy(() => import("./pages").then(m => ({ default: m.VideoPage })));
const SettingsPage = lazy(() => import("./pages").then(m => ({ default: m.SettingsPage })));
const ExperimentsPage = lazy(() => import("./pages").then(m => ({ default: m.ExperimentsPage })));
const PerformancePage = lazy(() => import("./pages").then(m => ({ default: m.PerformancePage })));
const MethodologyPage = lazy(() => import("./pages").then(m => ({ default: m.MethodologyPage })));
const SourcesPage = lazy(() => import("./pages").then(m => ({ default: m.SourcesPage })));

const navigation = [
  { to: "/", label: "Genel Bakış", icon: LayoutDashboard, end: true },
  { to: "/canli-kamera", label: "Canlı Kamera", icon: Camera },
  { to: "/video-analizi", label: "Video Analizi", icon: FileVideo2 },
  { to: "/algilama-ayarlari", label: "Algılama Ayarları", icon: Settings2 },
  { to: "/cdnet-deneyleri", label: "CDnet Deneyleri", icon: ScanLine },
  { to: "/performans", label: "Performans Analizi", icon: BarChart3 },
  { to: "/metodoloji", label: "Metodoloji", icon: BookOpenText },
  { to: "/kaynaklar", label: "Kaynaklar", icon: Library },
];

const titles: Record<string, { title: string; subtitle: string }> = {
  "/": { title: "Çalışma Alanı", subtitle: "Hareket Algılayan Güvenlik Kamerası · gerçek zamanlı algılama ve deney özeti." },
  "/canli-kamera": { title: "Canlı Kamera", subtitle: "Tarayıcı kamerasını gerçek Frame Differencing hattına bağlayın." },
  "/video-analizi": { title: "Video Analizi", subtitle: "Videoyu kare atlamadan sıralı olarak işleyin." },
  "/algilama-ayarlari": { title: "Algılama Ayarları", subtitle: "Threshold, blur ve kontur alanı parametrelerini yönetin." },
  "/cdnet-deneyleri": { title: "CDnet Deneyleri", subtitle: "Final sekanslarında Sabit/Otsu karşılaştırması." },
  "/performans": { title: "Performans Analizi", subtitle: "Gerçek deney sonuçlarını inceleyin ve karşılaştırın." },
  "/metodoloji": { title: "Metodoloji", subtitle: "Frame Differencing işlem hattının görsel açıklaması." },
  "/kaynaklar": { title: "Kaynaklar", subtitle: "Yöntem, veri seti ve OpenCV referansları." },
};

function Shell() {
  const location = useLocation();
  const [service, setService] = useState<"checking" | "online" | "offline">("checking");
  useEffect(() => {
    let active = true;
    const check = async () => {
      try { await getHealth(); if (active) setService("online"); }
      catch { if (active) setService("offline"); }
    };
    void check();
    const timer = window.setInterval(check, 15000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);
  const page = titles[location.pathname] ?? titles["/"];
  return <div className="app-shell">
    <aside className="tool-rail">
      <NavLink to="/" className="rail-brand" aria-label="Hareket Algılayan Güvenlik Kamerası"><ScanLine size={24} /></NavLink>
      <nav aria-label="Ana menü">
        {navigation.map(({ to, label, icon: Icon, end }) => <NavLink
          key={to} to={to} end={end} title={label}
          className={({ isActive }) => `rail-link${isActive ? " active" : ""}`}
        ><Icon size={20} /><span>{label}</span></NavLink>)}
      </nav>
      <div className="rail-footer"><ShieldCheck size={20} /><span>Frame<br />Differencing</span></div>
    </aside>
    <main className="workspace">
      <header className="work-header">
        <div className="project-identity"><span>SUDENAZ / GÖRÜNTÜ İŞLEME</span><strong>Hareket Algılayan Güvenlik Kamerası</strong></div>
        <div className="header-context"><div className={`service-indicator ${service}`}><span /><b>{service === "checking" ? "Kontrol ediliyor" : service === "online" ? "Backend bağlı" : "Backend çevrimdışı"}</b></div><div className="header-separator" /><div className="header-method"><Activity size={15} /><span>Aktif yöntem</span><strong>Frame Differencing</strong></div></div>
      </header>
      <div className="workspace-content">
        <div className="workspace-heading">
          <div><div className="breadcrumb"><span>Sudenaz Projesi</span><ChevronRight size={13} /><b>{page.title}</b></div><h1>{page.title}</h1><p>{page.subtitle}</p></div>
          <div className="workspace-badge"><span>CV</span><div><strong>Görüntü İşleme Lab</strong><small>Canlı · Video · CDnet</small></div></div>
        </div>
        <Suspense fallback={<div className="work-panel empty-state">Sayfa yükleniyor...</div>}><Outlet /></Suspense>
      </div>
    </main>
  </div>;
}

export default function App() {
  return <Routes><Route element={<Shell />}>
    <Route index element={<OverviewPage />} />
    <Route path="canli-kamera" element={<LivePage />} />
    <Route path="video-analizi" element={<VideoPage />} />
    <Route path="algilama-ayarlari" element={<SettingsPage />} />
    <Route path="cdnet-deneyleri" element={<ExperimentsPage />} />
    <Route path="performans" element={<PerformancePage />} />
    <Route path="metodoloji" element={<MethodologyPage />} />
    <Route path="kaynaklar" element={<SourcesPage />} />
    <Route path="*" element={<OverviewPage />} />
  </Route></Routes>;
}
