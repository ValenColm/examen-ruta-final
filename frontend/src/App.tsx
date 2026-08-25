import { useEffect, useState } from "react";
import { t } from "./i18n";
import { AvistamientoForm } from "./components/AvistamientoForm";
import { HistoryList } from "./components/HistoryList";
import { CopilotPanel } from "./components/CopilotPanel";
import { Profile } from "./components/Profile";
import { AuthPanel } from "./components/AuthPanel";
import { getToken, getStoredUser, clearSession, authFetch, type AuthUser } from "./utils/auth";

export default function App() {
  const [user, setUser] = useState<AuthUser | null>(getStoredUser());
  const [ready, setReady] = useState(false);

  useEffect(() => {
    // Si hay token guardado lo validamos con una petición real
    const check = async () => {
      if (!getToken()) { setReady(true); return; }
      try {
        const res = await authFetch("/api/avistamientos?limite=1");
        if (res.status === 401) { clearSession(); setUser(null); }
      } catch { /* offline: mantenemos sesión */ }
      setReady(true);
    };
    check();
  }, []);

  if (!ready) return <div style={{ padding: 24 }}>{t("history.carga")}</div>;
  if (!user) return <AuthPanel onAuthed={setUser} />;

  // fetcher con keyset: marker = ultimo id
  const fetcher = async (marker?: number) => {
    const qs = new URLSearchParams({ limite: "10", ...(marker ? { marker: String(marker) } : {}) });
    const res = await authFetch(`/api/avistamientos?${qs}`);
    if (!res.ok) throw new Error("fetch error");
    const json = await res.json();
    return { datos: json.data, hasMore: json.meta.tiene_siguiente };
  };

  const onCreate = async (data: any) => {
    const res = await authFetch("/api/avistamientos", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
    if (!res.ok) throw new Error("create failed");
  };

  const onAsk = async (q: string) => {
    const res = await authFetch("/api/copilot/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: q }) });
    if (!res.ok) throw new Error("copilot error");
    const json = await res.json();
    return { answer: json.answer, citas: json.citas || [] };
  };

  const onLogout = () => {
    clearSession();
    setUser(null);
  };

  return (
    <div style={{ fontFamily: "system-ui", padding: 12 }}>
      <h1>{t("app.title")}</h1>
      {/* 3 zonas responsivas: grid 1 col móvil, 3 cols desktop */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 12 }}>
        <section>
          <h2>{t("nav.map")}</h2>
          <AvistamientoForm onCreate={onCreate} />
          <HistoryList actor={user} fetcher={fetcher} />
        </section>
        <section>
          <CopilotPanel onAsk={onAsk} />
        </section>
        <section>
          <Profile user={user} onLogout={onLogout} />
        </section>
      </div>
    </div>
  );
}
