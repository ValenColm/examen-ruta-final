import { useState, useCallback, useRef, useEffect } from "react";

type FetchPage = (marker?: number) => Promise<{ datos: any[]; hasMore: boolean }>;

export function useKeysetHistory(fetchPage: FetchPage) {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(true);
  const markerRef = useRef<number | undefined>(undefined);
  const scrollRef = useRef<HTMLDivElement>(null);
  const scrollPos = useRef(0);

  const loadMore = useCallback(async () => {
    if (loading || !hasMore) return;
    setLoading(true); setError(null);
    // preservar scroll
    if (scrollRef.current) scrollPos.current = scrollRef.current.scrollTop;
    try {
      const res = await fetchPage(markerRef.current);
      setItems(prev => [...prev, ...res.datos]);
      if (res.datos.length) markerRef.current = res.datos[res.datos.length - 1].id;
      setHasMore(res.hasMore);
    } catch (e: any) {
      setError(e.message || "error");
    } finally {
      setLoading(false);
      requestAnimationFrame(() => { if (scrollRef.current) scrollRef.current.scrollTop = scrollPos.current; });
    }
  }, [fetchPage, loading, hasMore]);

  useEffect(() => { loadMore(); }, []); // carga inicial diferida (lazy)

  return { items, loading, error, hasMore, loadMore, scrollRef, isEmpty: !loading && items.length === 0 };
}
