import { useState } from "react";
import { t } from "../i18n";

type Estado = "idle" | "pendiente" | "enviado" | "fallido";
export function AvistamientoForm({ onCreate }: { onCreate: (data: any) => Promise<void> }) {
  const [estado, setEstado] = useState<Estado>("idle");
  const [form, setForm] = useState({ obs_ref: "", especie_id: 1, sitio_id: 1, clasificacion: 1, lat: 1.27, lon: -78.09, notas_campo: "" });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setEstado("pendiente");
    try {
      await onCreate(form);
      setEstado("enviado");
      setTimeout(() => setEstado("idle"), 1500);
    } catch {
      setEstado("fallido");
    }
  };

  return (
    <form onSubmit={submit} style={{ display: "grid", gap: 8 }}>
      <h3>{t("avistamiento.registrar")}</h3>
      <input placeholder="obs_ref" value={form.obs_ref} onChange={e => setForm({ ...form, obs_ref: e.target.value })} required />
      <select value={form.clasificacion} onChange={e => setForm({ ...form, clasificacion: Number(e.target.value) })}>
        <option value={1}>{t("profile.nivel.1")}</option><option value={2}>{t("profile.nivel.2")}</option><option value={3}>{t("profile.nivel.3")}</option>
      </select>
      <textarea placeholder="notas_campo" value={form.notas_campo} onChange={e => setForm({ ...form, notas_campo: e.target.value })} />
      <button type="submit" disabled={estado === "pendiente"}>
        {estado === "idle" ? t("avistamiento.registrar") : estado === "pendiente" ? t("avistamiento.estado.pendiente") : estado === "enviado" ? t("avistamiento.estado.enviado") : t("avistamiento.estado.fallido")}
      </button>
    </form>
  );
}
