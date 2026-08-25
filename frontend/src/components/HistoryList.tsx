import { t } from "../i18n";
import { useKeysetHistory } from "../hooks/useKeysetHistory";
import { displayCoords } from "../utils/security";

export function HistoryList({ actor, fetcher }: { actor: { id: number; acreditacion: number }; fetcher: (marker?: number) => Promise<{ datos: any[]; hasMore: boolean }> }) {
  const { items, loading, error, hasMore, loadMore, scrollRef, isEmpty } = useKeysetHistory(fetcher);

  if (loading && items.length === 0) return <p>{t("history.carga")}</p>;
  if (error) return <p>{t("history.error")}: {error}</p>;
  if (isEmpty) return <p>{t("history.vacio")}</p>;

  return (
    <div ref={scrollRef} style={{ maxHeight: 400, overflowY: "auto" }} onScroll={e => {
      const el = e.currentTarget; if (el.scrollHeight - el.scrollTop - el.clientHeight < 100 && hasMore && !loading) loadMore();
    }}>
      {items.map(a => {
        const coords = displayCoords(a, actor);
        return (
          <div key={a.id} style={{ border: "1px solid #ddd", padding: 8, margin: 4 }}>
            <b>{a.obs_ref}</b> — {a.nombre_comun} ({a.clasificacion}) {coords.ofuscado && <em>{t("avistamiento.ofuscado")}</em>}
            <div>Lat: {coords.lat} Lon: {coords.lon} {coords.ofuscado ? "" : `(${a.latitud_exacta}, ${a.longitud_exacta})`}</div>
            <div>{a.notas_campo}</div>
          </div>
        );
      })}
      {hasMore && <button onClick={loadMore} disabled={loading}>{loading ? t("history.carga") : t("history.cargarMas")}</button>}
    </div>
  );
}
