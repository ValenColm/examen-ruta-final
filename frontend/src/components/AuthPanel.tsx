import { useState } from "react";
import { t } from "../i18n";
import { apiLogin, apiRegister } from "../utils/auth";

export function AuthPanel({ onAuthed }: { onAuthed: (user: any) => void }) {
  const [modo, setModo] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [nombre, setNombre] = useState("");
  const [cargo, setCargo] = useState("Investigador");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const user = modo === "login"
        ? await apiLogin(email, password)
        : await apiRegister(nombre, email, password, cargo);
      onAuthed(user);
    } catch (err: any) {
      setError(err?.message ?? "Error");
    } finally {
      setBusy(false);
    }
  };

  const inputStyle = { width: "100%", padding: 6, marginBottom: 8, boxSizing: "border-box" as const };

  return (
    <div style={{ border: "1px solid #888", padding: 16, maxWidth: 360, margin: "40px auto" }}>
      <h2>{t("app.title")}</h2>
      <div style={{ display: "flex", gap: 8, margin: "12px 0" }}>
        <button onClick={() => setModo("login")} disabled={modo === "login"}>{t("auth.login")}</button>
        <button onClick={() => setModo("register")} disabled={modo === "register"}>{t("auth.register")}</button>
      </div>
      <form onSubmit={submit}>
        {modo === "register" && (
          <>
            <input style={inputStyle} placeholder={t("auth.nombre")} value={nombre} onChange={e => setNombre(e.target.value)} required minLength={2} />
            <input style={inputStyle} placeholder={t("auth.cargo")} value={cargo} onChange={e => setCargo(e.target.value)} required minLength={2} />
          </>
        )}
        <input style={inputStyle} type="email" placeholder={t("auth.email")} value={email} onChange={e => setEmail(e.target.value)} required />
        <input style={inputStyle} type="password" placeholder={t("auth.password")} value={password} onChange={e => setPassword(e.target.value)} required minLength={modo === "register" ? 8 : 1} />
        {error && <p style={{ color: "#c0392b", fontSize: 13 }}>{error}</p>}
        <button type="submit" disabled={busy} style={{ width: "100%", padding: 8 }}>
          {busy ? "..." : modo === "login" ? t("auth.login") : t("auth.register")}
        </button>
      </form>
      {modo === "register" && (
        <p style={{ fontSize: 12, color: "#666", marginTop: 8 }}>{t("auth.nivelNota")}</p>
      )}
    </div>
  );
}
