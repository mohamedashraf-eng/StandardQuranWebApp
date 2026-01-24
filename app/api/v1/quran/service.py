from app.api.v1.quran.providers.quran_com import QuranComProvider
from app.api.v1.quran.schemas import QuranResponse
from app.core.cache import cache_response

class QuranService:
    def __init__(self):
        self.provider = QuranComProvider()

    async def get_full_quran(
        self,
        riwayah: str = "hafs",
        script: str = "uthmani",
        include_tajweed: bool = True,
    ) -> QuranResponse:
        return await self.provider.get_full_quran(
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )
    
    @cache_response(expire=86400) # Cache for 24 hours
    async def get_surah(
        self,
        surah_number: int,
        riwayah: str = "hafs",
        script: str = "uthmani",
        include_tajweed: bool = True,
    ) -> QuranResponse:
        return await self.provider.get_surah(
            surah_number=surah_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )

    async def get_ayah(
        self,
        surah_number: int,
        ayah_number: int,
        riwayah: str = "hafs",
        script: str = "uthmani",
        include_tajweed: bool = True,
    ) -> QuranResponse:
        return await self.provider.get_ayah(
            surah_number=surah_number,
            ayah_number=ayah_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )

    async def get_juz(
        self,
        juz_number: int,
        riwayah: str = "hafs",
        script: str = "uthmani",
        include_tajweed: bool = True,
    ) -> QuranResponse:
        return await self.provider.get_juz(
            juz_number=juz_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )

    async def get_hizb(
        self,
        hizb_number: int,
        riwayah: str = "hafs",
        script: str = "uthmani",
        include_tajweed: bool = True,
    ) -> QuranResponse:
        return await self.provider.get_hizb(
            hizb_number=hizb_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )

    async def get_rub(
        self,
        rub_number: int,
        riwayah: str = "hafs",
        script: str = "uthmani",
        include_tajweed: bool = True,
    ) -> QuranResponse:
        return await self.provider.get_rub(
            rub_number=rub_number,
            riwayah=riwayah,
            script=script,
            include_tajweed=include_tajweed,
        )
    
    @cache_response(expire=86400)
    async def get_page(self, page_number: int, **kwargs):
        return await self.provider.get_page(page_number=page_number, **kwargs)

    @cache_response(expire=3600) # Cache search for 1 hour
    async def search_quran(self, query: str, page: int):
        return await self.provider.search(query=query, page=page)

    @cache_response(expire=604800) # Cache tafsir for 1 week
    async def get_tafsir(self, surah: int, ayah: int, tafsir_id: int):
        return await self.provider.get_tafsir(surah, ayah, tafsir_id)