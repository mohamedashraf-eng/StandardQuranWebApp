from typing import Annotated, List
from fastapi import APIRouter, Query, Path, Depends, status

from app.api.v1.quran.service import QuranService
from app.api.v1.quran.schemas import QuranResponse, SearchResponse, TafsirContent, TafsirResource

# Initialize Router with metadata for better Swagger UI organization
quran_router = APIRouter(
    responses={status.HTTP_404_NOT_FOUND: {"description": "Resource not found"}}
)

# --- Dependencies ---

# We use a singleton-style instance for the service to benefit from connection pooling
_quran_service = QuranService()

async def get_quran_service() -> QuranService:
    """Dependency provider for the Quran Service."""
    return _quran_service

class QuranQueryParams:
    def __init__(
        self,
        riwayah: str = Query("hafs", description="The recitation style (e.g., 'hafs')."),
        script: str = Query("uthmani", description="The Arabic script type."),
        tajweed: bool = Query(True, description="Include Tajweed color-coding markers.")
    ):
        self.riwayah = riwayah
        self.script = script
        self.tajweed = tajweed

class TafsirQueryParams:
    def __init__(
        self,
        tafsir_id: int = Query(
            169, 
            description="Tafsir ID. Common: 169 (Ibn Kathir - Arabic), 164 (Ibn Kathir - English), 16 (Al-Muyassar)."
        )
    ):
        self.tafsir_id = tafsir_id

Service = Annotated[QuranService, Depends(get_quran_service)]
QueryParams = Annotated[QuranQueryParams, Depends()]
TafsirParams = Annotated[TafsirQueryParams, Depends()]

# --- Endpoints ---

@quran_router.get(
    "/",
    response_model=QuranResponse,
    summary="Retrieve the Entire Quran",
    description="Fetches all 114 Surahs. **Warning:** This returns a very large JSON payload.",
)
async def get_full_quran(params: QueryParams, service: Service):
    return await service.get_full_quran(
        riwayah=params.riwayah, 
        script=params.script, 
        include_tajweed=params.tajweed
    )

@quran_router.get(
    "/surah/{surah_number}",
    response_model=QuranResponse,
    summary="Get Surah by Number",
    description="Retrieve all verses for a specific Surah (1 to 114).",
)
async def get_surah(
    surah_number: Annotated[int, Path(title="Surah Number", ge=1, le=114)],
    params: QueryParams,
    service: Service
):
    return await service.get_surah(
        surah_number=surah_number,
        riwayah=params.riwayah,
        script=params.script,
        include_tajweed=params.tajweed
    )

@quran_router.get(
    "/surah/{surah_number}/ayah/{ayah_number}",
    response_model=QuranResponse,
    summary="Get Specific Ayah",
    description="Retrieve a single verse using Surah and Ayah indices.",
)
async def get_ayah(
    surah_number: Annotated[int, Path(ge=1, le=114)],
    ayah_number: Annotated[int, Path(ge=1, le=286)],
    params: QueryParams,
    service: Service
):
    return await service.get_ayah(
        surah_number=surah_number,
        ayah_number=ayah_number,
        riwayah=params.riwayah,
        script=params.script,
        include_tajweed=params.tajweed
    )

@quran_router.get(
    "/juz/{juz_number}",
    response_model=QuranResponse,
    summary="Get Verses by Juz",
    description="Retrieve all verses belonging to a specific Juz (1 to 30).",
)
async def get_juz(
    juz_number: Annotated[int, Path(title="Juz Number", ge=1, le=30)],
    params: QueryParams,
    service: Service
):
    return await service.get_juz(
        juz_number=juz_number,
        riwayah=params.riwayah,
        script=params.script,
        include_tajweed=params.tajweed
    )

@quran_router.get(
    "/hizb/{hizb_number}",
    response_model=QuranResponse,
    summary="Get Verses by Hizb",
    description="Retrieve all verses belonging to a specific Hizb (1 to 60).",
)
async def get_hizb(
    hizb_number: Annotated[int, Path(title="Hizb Number", ge=1, le=60)],
    params: QueryParams,
    service: Service
):
    return await service.get_hizb(
        hizb_number=hizb_number,
        riwayah=params.riwayah,
        script=params.script,
        include_tajweed=params.tajweed
    )

@quran_router.get(
    "/rub/{rub_number}",
    response_model=QuranResponse,
    summary="Get Verses by Rub el Hizb",
    description="Retrieve all verses belonging to a specific Rub el Hizb (1 to 240).",
)
async def get_rub(
    rub_number: Annotated[int, Path(title="Rub Number", ge=1, le=240)],
    params: QueryParams,
    service: Service
):
    return await service.get_rub(
        rub_number=rub_number,
        riwayah=params.riwayah,
        script=params.script,
        include_tajweed=params.tajweed
    )

@quran_router.get(
    "/search",
    response_model=SearchResponse,
    summary="Search the Quran",
)
async def search_quran(
    service: Service,                                # 1. No default
    q: Annotated[str, Query(min_length=3)],          # 2. No default
    page: Annotated[int, Query(ge=1)] = 1,           # 3. Has default (= 1)
):
    return await service.search_quran(query=q, page=page)


@quran_router.get(
    "/page/{page_number}",
    response_model=QuranResponse,
    summary="Get Verses by Mushaf Page",
)
async def get_page(
    page_number: Annotated[int, Path(ge=1, le=604)], # No default
    params: QueryParams,                             # No default
    service: Service,                                # No default
):
    # This one was likely fine, but keep order consistent
    return await service.get_page(
        page_number=page_number,
        riwayah=params.riwayah,
        script=params.script,
        include_tajweed=params.tajweed
    )


@quran_router.get(
    "/tafsir/{surah_number}/{ayah_number}",
    response_model=TafsirContent,
    summary="Get Ayah Tafsir",
)
async def get_tafsir(
    surah_number: Annotated[int, Path(ge=1, le=114)], # No default
    ayah_number: Annotated[int, Path(ge=1, le=286)],  # No default
    tafsir_params: TafsirParams,                      # No default
    service: Service,                                 # No default
):
    return await service.get_tafsir(
        surah=surah_number,
        ayah=ayah_number,
        tafsir_id=tafsir_params.tafsir_id
    )

@quran_router.get(
    "/tafsirs/list",
    response_model=List[TafsirResource],
    summary="List All Available Tafsir Providers",
    description="Use this to find the correct ID for English or Arabic Tafsirs."
)
async def list_available_tafsirs(service: Service):
    return await service.provider.list_tafsirs()