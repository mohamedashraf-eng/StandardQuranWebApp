from abc import ABC, abstractmethod
from app.api.v1.quran.schemas import QuranResponse


class QuranProvider(ABC):
    """
    Abstract provider for Quran data.
    """

    @abstractmethod
    async def get_full_quran(
        self,
        riwayah: str,
        script: str,
        include_tajweed: bool,
    ) -> QuranResponse:
        pass

    @abstractmethod
    async def get_surah(
        self,
        surah_number: int,
        riwayah: str,
        script: str,
        include_tajweed: bool,
    ) -> QuranResponse:
        pass

    @abstractmethod
    async def get_ayah(
        self,
        surah_number: int,
        ayah_number: int,
        riwayah: str,
        script: str,
        include_tajweed: bool,
    ) -> QuranResponse:
        pass

    @abstractmethod
    async def get_juz(
        self,
        juz_number: int,
        riwayah: str,
        script: str,
        include_tajweed: bool,
    ) -> QuranResponse:
        pass

    @abstractmethod
    async def get_hizb(
        self,
        hizb_number: int,
        riwayah: str,
        script: str,
        include_tajweed: bool,
    ) -> QuranResponse:
        pass

    @abstractmethod
    async def get_rub(
        self,
        rub_number: int,
        riwayah: str,
        script: str,
        include_tajweed: bool,
    ) -> QuranResponse:
        pass