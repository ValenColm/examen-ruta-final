from fastapi import APIRouter, Depends, Query
from app.api.middlewares.auth_middleware import get_current_actor
from app.application import use_cases
from app.infrastructure.repositories import avistamiento_repo
from app.api.schemas import AvistamientoCreate, AvistamientoUpdate, AvistamientoResponse, ListResponse

router = APIRouter(prefix="/avistamientos", tags=["Avistamientos"])

@router.get("", response_model=ListResponse, summary="Listar avistamientos", description="Lista avistamientos con filtros opcionales y paginación por cursor (marker). RLS aplicado automáticamente.")
async def listar(
    especie_id: int | None = Query(None, description="Filtrar por especie"),
    sitio_id: int | None = Query(None, description="Filtrar por sitio"),
    clasificacion: int | None = Query(None, ge=1, le=3, description="Filtrar por clasificación"),
    limite: int = Query(20, ge=1, le=100, description="Límite de resultados"),
    marker: int | None = Query(None, description="Cursor para paginación (ID del último visto)"),
    actor=Depends(get_current_actor)
):
    res = await avistamiento_repo.listar_avistamientos(actor["userId"], especie_id, sitio_id, clasificacion, limite, marker)
    return {"success": True, "data": res["datos"], "meta": {"limite": limite, "has_more": res["has_more"]}}

@router.get("/{av_id}", response_model=AvistamientoResponse, summary="Obtener avistamiento por ID", description="Detalle de un avistamiento (RLS filtra por acreditación/autor)")
async def get_one(av_id: int, actor=Depends(get_current_actor)):
    row = await avistamiento_repo.encontrar_avistamiento(actor["userId"], av_id)
    if not row:
        return {"success": False, "error": {"codigo":"NOT_FOUND","mensaje":"No encontrado o sin acceso"}}
    return {"success": True, "data": row}

@router.post("", response_model=AvistamientoResponse, status_code=201, summary="Crear avistamiento", description="Registra nuevo avistamiento. Trigger genera embedding vectorial automáticamente.")
async def crear(body: AvistamientoCreate, actor=Depends(get_current_actor)):
    row = await use_cases.registrar_avistamiento_uc(actor["userId"], {**body.model_dump(), "obs_ref": body.obs_ref})
    return {"success": True, "data": row}

@router.put("/{av_id}", response_model=AvistamientoResponse, summary="Editar o anular avistamiento", description="Actualiza clasificación/notas o anula (nueva_clasificacion=null). Solo autor o acreditación >= clasificación.")
async def editar(av_id: int, body: AvistamientoUpdate, actor=Depends(get_current_actor)):
    res = await avistamiento_repo.editar_o_anular(actor["userId"], av_id, body.nueva_clasificacion, body.nuevas_notas)
    if not res or res.get("mensaje","").startswith("NO_PERMISO"):
        return {"success": False, "error": {"codigo":"PERMISSION_DENIED","mensaje": res.get("mensaje") if res else "Sin permiso"}}
    return {"success": True, "data": res}
