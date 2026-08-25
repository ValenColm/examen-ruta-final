import { useState } from "react";
import { t } from "../i18n";

export function CopilotPanel({ onAsk }: { onAsk: (q: string) => Promise<{ answer: string; citas: string[] }> }) {
  const [q, setQ] = useState("");
  const [ans, setAns] = useState<{ answer: string; citas: string[] } | null>(null);
  const [loading, setLoading] = useState(false);

  const ask = async () => {
    setLoading(true);
    try {
      const res = await onAsk(q);
      setAns(res);
    } catch (e: any) {
      setAns({ answer: t("copilot.negativa"), citas: [] });
    } finally { setLoading(false); }
  };

  return (
    <div style={{ border: "1px solid #888", padding: 12 }}>
      <h3>{t("nav.copilot")}</h3>
      <input style={{ width: "100%" }} placeholder={t("copilot.placeholder")} value={q} onChange={e => setQ(e.target.value)} />
      <button onClick={ask} disabled={loading || !q}>{loading ? t("history.carga") : t("copilot.preguntar")}</button>
      {ans && (
        <div>
          <p>{ans.answer}</p>
          {ans.citas.length > 0 && <small>{t("copilot.cita")}: {ans.citas.join(", ")}</small>}
        </div>
      )}
    </div>
  );
}
