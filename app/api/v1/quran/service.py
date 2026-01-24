import logging
from typing import Dict, Any

# Assuming these imports are correct based on the file path structure
from app.api.v1.quran.providers.quran_com import QuranComProvider
from app.api.v1.quran.schemas import QuranResponse
from app.core.cache import cache_response

# Set up logger for this module
from app.core.logging import get_logger
logger = get_logger(__name__)

# --- Default Query Parameters ---
DEFAULT_RIWAYAH = "hafs"
DEFAULT_SCRIPT = "uthmani"
DEFAULT_INCLUDE_TAJWEED = True

# --- Cache Expiration Times (in seconds) ---
CACHE_EXPIRY_FULL_QURAN = 604800  # 1 Week (very stable)
CACHE_EXPIRY_POSITIONAL = 86400  # 24 Hours
CACHE_EXPIRY_SEARCH = 3600       # 1 Hour
CACHE_EXPIRY_TAFSIR = 604800     # 1 Week

class QuranService:
    """
    Service layer for accessing Quranic data, utilizing a data provider 
    and implementing caching for performance.
    """
    def __init__(self):
        """
        Initializes the service with the primary data provider.
        """
        self.provider = QuranComProvider()
        logger.debug("QuranService initialized with QuranComProvider.")

    # --- Full Quran and Primary Unit Queries ---
    
    # Caching the full Quran response is highly beneficial, extending to 1 week.
    @cache_response(expire=CACHE_EXPIRY_FULL_QURAN) 
    async def get_full_quran(
        self,
        riwayah: str = DEFAULT_RIWAYAH,
        script: str = DEFAULT_SCRIPT,
        include_tajweed: bool = DEFAULT_INCLUDE_TAJWEED,
    ) -> QuranResponse:
        """Retrieves the entire Quran."""
        logger.info("Fetching full Quran.")
        return await self.provider.get_full_quran(
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )
    
    @cache_response(expire=CACHE_EXPIRY_POSITIONAL) 
    async def get_surah(
        self,
        surah_number: int,
        riwayah: str = DEFAULT_RIWAYAH,
        script: str = DEFAULT_SCRIPT,
        include_tajweed: bool = DEFAULT_INCLUDE_TAJWEED,
    ) -> QuranResponse:
        """Retrieves a specific Surah (Chapter) of the Quran."""
        logger.info(f"Fetching Surah: {surah_number}.")
        return await self.provider.get_surah(
            surah_number=surah_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )

    # --- Ayah/Verse Level Query ---

    async def get_ayah(
        self,
        surah_number: int,
        ayah_number: int,
        riwayah: str = DEFAULT_RIWAYAH,
        script: str = DEFAULT_SCRIPT,
        include_tajweed: bool = DEFAULT_INCLUDE_TAJWEED,
    ) -> QuranResponse:
        """Retrieves a specific Ayah (Verse) by Surah and Ayah number."""
        logger.info(f"Fetching Ayah: {surah_number}:{ayah_number}.")
        # Ayah is often queried as a sub-set of Surah, caching at Surah level covers most
        # but the specific Ayah endpoint is left uncached to ensure freshness/flexibility if needed.
        return await self.provider.get_ayah(
            surah_number=surah_number,
            ayah_number=ayah_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )

    # --- Organisational Unit Queries (Juz, Hizb, Rub, Page) ---

    @cache_response(expire=CACHE_EXPIRY_POSITIONAL)
    async def get_juz(
        self,
        juz_number: int,
        riwayah: str = DEFAULT_RIWAYAH,
        script: str = DEFAULT_SCRIPT,
        include_tajweed: bool = DEFAULT_INCLUDE_TAJWEED,
    ) -> QuranResponse:
        """Retrieves a specific Juz (Section)."""
        logger.info(f"Fetching Juz: {juz_number}.")
        return await self.provider.get_juz(
            juz_number=juz_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )

    @cache_response(expire=CACHE_EXPIRY_POSITIONAL)
    async def get_hizb(
        self,
        hizb_number: int,
        riwayah: str = DEFAULT_RIWAYAH,
        script: str = DEFAULT_SCRIPT,
        include_tajweed: bool = DEFAULT_INCLUDE_TAJWEED,
    ) -> QuranResponse:
        """Retrieves a specific Hizb (Sub-section of Juz)."""
        logger.info(f"Fetching Hizb: {hizb_number}.")
        return await self.provider.get_hizb(
            hizb_number=hizb_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )

    @cache_response(expire=CACHE_EXPIRY_POSITIONAL)
    async def get_rub(
        self,
        rub_number: int,
        riwayah: str = DEFAULT_RIWAYAH,
        script: str = DEFAULT_SCRIPT,
        include_tajweed: bool = DEFAULT_INCLUDE_TAJWEED,
    ) -> QuranResponse:
        """Retrieves a specific Rub (Quarter of Hizb)."""
        logger.info(f"Fetching Rub: {rub_number}.")
        return await self.provider.get_rub(
            rub_number=rub_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )
    
    @cache_response(expire=CACHE_EXPIRY_POSITIONAL)
    async def get_page(self, page_number: int, **kwargs: Dict[str, Any]) -> QuranResponse:
        """Retrieves content for a specific Page number."""
        logger.info(f"Fetching Page: {page_number}.")
        # **kwargs allows passing riwayah, script, etc. from the API endpoint
        return await self.provider.get_page(page_number=page_number, **kwargs)

    # --- Search and Tafsir Queries ---

    @cache_response(expire=CACHE_EXPIRY_SEARCH)
    async def search_quran(self, query: str, page: int) -> QuranResponse:
        """
        Searches the Quran for a given query string.
        """
        logger.info(f"Searching Quran for query: '{query[:50]}' (Page: {page}).")
        return await self.provider.search(query=query, page=page)

    @cache_response(expire=CACHE_EXPIRY_TAFSIR) 
    async def get_tafsir(self, surah: int, ayah: int, tafsir_id: int) -> QuranResponse:
        """
        Retrieves Tafsir (exegesis) for a specific Ayah using a Tafsir ID.
        """
        logger.info(f"Fetching Tafsir ID {tafsir_id} for Ayah {surah}:{ayah}.")
        return await self.provider.get_tafsir(surah, ayah, tafsir_id)