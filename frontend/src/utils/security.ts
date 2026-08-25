// Ofuscación de coordenadas si clasificacion > acreditacion y no es autor
export function displayCoords(a: { latitud_exacta: number; longitud_exacta: number; clasificacion: number; investigador_id: number }, actor: { id: number; acreditacion: number }): { lat: string; lon: string; ofuscado: boolean } {
  const puedeVer = a.clasificacion <= actor.acreditacion || a.investigador_id === actor.id;
  if (puedeVer) return { lat: String(a.latitud_exacta), lon: String(a.longitud_exacta), ofuscado: false };
  // ofuscar a 1 decimal (~11km) y ocultar exactas
  return { lat: a.latitud_exacta.toFixed(1) + "±", lon: a.longitud_exacta.toFixed(1) + "±", ofuscado: true };
}
