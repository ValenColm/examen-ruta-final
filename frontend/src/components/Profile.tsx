import { t, setLang, getLang } from "../i18n";
import type { AuthUser } from "../utils/auth";

export function Profile({ user, onLogout }: { user: AuthUser; onLogout?: () => void }) {
  return (
    <div style={{ border: "1px solid #888", padding: 12 }}>
      <h3>{t("nav.profile")}</h3>
      <p>{user.nombre} — {user.email} — {user.cargo}</p>
      <p>{t("profile.acreditacion")}: {t(`profile.nivel.${user.acreditacion}`)} ({user.acreditacion})</p>
      <select value={getLang()} onChange={e => setLang(e.target.value as any)}>
        <option value="es">ES</option><option value="en">EN</option>
      </select>
      {onLogout && (
        <button onClick={onLogout} style={{ display: "block", marginTop: 10 }}>
          {t("profile.salir")}
        </button>
      )}
    </div>
  );
}
