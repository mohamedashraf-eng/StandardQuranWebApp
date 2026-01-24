import httpx
import asyncio
from typing import List, Dict, Any, Optional
from app.api.v1.quran.providers.base import QuranProvider
from app.api.v1.quran.schemas import (
    QuranResponse,
    QuranMeta,
    Surah,
    Ayah,
    TafsirResource,
    Word,
    TafsirContent,
    SearchResponse,
    SearchResult
)
from fastapi import HTTPException
import logging

# Set up logger for this module
from app.core.logging import get_logger
logger = get_logger(__name__)

class QuranComProvider(QuranProvider):
    """
    Data provider for Quranic data using the api.quran.com API.
    Handles data fetching, schema mapping, and error handling.
    """
    BASE_URL = "https://api.quran.com/api/v4"
    RECITER_ID = 7  # 7 = Mishary Rashid Alafasy
    HTTP_TIMEOUT = 30.0 # Default timeout for long operations (e.g., Juz, Hizb)

    # --- Private Helpers: Configuration and Mapping ---

    def _get_params(self, include_tajweed: bool) -> Dict[str, Any]:
        """Configures API parameters for verse fetching."""
        fields = "text_uthmani,chapter_id,verse_number,juz_number,hizb_number,rub_el_hizb_number,sajdah_number,sajdah_type"
        if include_tajweed:
            fields += ",text_uthmani_tajweed"
        
        return {
            "language": "en",              # To get word translations
            "fields": fields,
            "words": True,                 # Required for word-level data
            "word_fields": "text_uthmani,audio_url",
            "word_translation": "en",      # Request English word translation
            "word_transliteration": "en",  # Request English word transliteration
            "audio": self.RECITER_ID,      # Reciter ID
        }

    def _map_ayah(self, v: Dict[str, Any]) -> Ayah:
        """Maps raw API verse dictionary to the internal Ayah schema."""
        words = []
        for w in v.get("words", []):
            trans_obj = w.get("translation", {})
            tlit_obj = w.get("transliteration", {})
            
            # Protocol-relative audio URL fix
            w_audio = w.get("audio_url")
            if w_audio and w_audio.startswith("//"):
                w_audio = f"https:{w_audio}"

            words.append(Word(
                id=w["id"],
                position=w["position"],
                text=w["text_uthmani"],
                translation=trans_obj.get("text") if isinstance(trans_obj, dict) else None,
                transliteration=tlit_obj.get("text") if isinstance(tlit_obj, dict) else None,
                audio_url=w_audio
            ))
        
        # Verse-level audio handling (API returns relative path)
        verse_audio = v.get("audio", {}).get("url")
        if verse_audio and not verse_audio.startswith("http"):
            verse_audio = f"https://download.quranicaudio.com/quran/{verse_audio}"

        return Ayah(
            ayah_number=v["verse_number"],
            surah_number=v.get("chapter_id") or int(v["verse_key"].split(":")[0]),
            juz=v["juz_number"],
            hizb=v["hizb_number"],
            rub=v["rub_el_hizb_number"],
            text=v["text_uthmani"],
            text_tajweed=v.get("text_uthmani_tajweed"),
            audio_url=verse_audio,
            words=words,
            sajdah=v.get("sajdah_number") is not None,
            sajdah_number=v.get("sajdah_number"),
            sajdah_type=v.get("sajdah_type")
        )

    async def _get_chapter_map(self, client: httpx.AsyncClient) -> Dict[int, Dict]:
        """Fetches all chapter metadata for name/type lookup."""
        try:
            res = await client.get(f"{self.BASE_URL}/chapters", timeout=10.0)
            res.raise_for_status()
            chapters = res.json()["chapters"]
            return {c["id"]: c for c in chapters}
        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to fetch chapter map: {e}")
            raise HTTPException(status_code=e.response.status_code, detail="Failed to fetch Quran metadata.")
        except Exception as e:
            logger.error(f"Error fetching chapter map: {e}")
            raise HTTPException(status_code=500, detail="Internal API connection error.")

    async def _build_quran_response(
        self, 
        verses_data: List[Dict], 
        riwayah: str, 
        script: str, 
        chapter_map: Dict[int, Dict],
        juz_number: Optional[int] = None,
        hizb_number: Optional[int] = None,
        rub_number: Optional[int] = None,
    ) -> QuranResponse:
        """Groups flat verse lists into Surah objects and auto-fills Meta fields."""
        
        if verses_data:
            first_v = verses_data[0]
            # Use provided positional number or infer from the first verse
            juz_number = juz_number or first_v.get("juz_number")
            hizb_number = hizb_number or first_v.get("hizb_number")
            rub_number = rub_number or first_v.get("rub_el_hizb_number")

        grouped: Dict[int, List[Ayah]] = {}
        for v in verses_data:
            ayah = self._map_ayah(v)
            grouped.setdefault(ayah.surah_number, []).append(ayah)

        surahs = []
        for surah_num in sorted(grouped.keys()):
            info = chapter_map.get(surah_num, {})
            surahs.append(Surah(
                surah_number=surah_num,
                name_arabic=info.get("name_arabic", ""),
                name_english=info.get("name_simple", ""),
                revelation_type=info.get("revelation_place", ""),
                bismillah_pre=info.get("bismillah_pre", True),
                ayahs=grouped[surah_num]
            ))

        return QuranResponse(
            meta=QuranMeta(
                riwayah=riwayah, 
                script=script, 
                language="ar",
                juz_number=juz_number,
                hizb_number=hizb_number,
                rub_number=rub_number
            ),
            surahs=surahs
        )

    # --- Public Methods: Bulk and Positional Queries ---

    async def get_full_quran(self, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        """Fetches the entire Quran (note: this endpoint may lack full word-level detail)."""
        logger.info("Fetching full Quran using bulk text endpoint.")
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                # Use a specific text-optimized endpoint for bulk data
                url = f"{self.BASE_URL}/quran/verses/{'uthmani_tajweed' if include_tajweed else 'uthmani'}"
                v_res = await client.get(url)
                v_res.raise_for_status()
                raw_verses = v_res.json()["verses"]
                
                chapter_map = await self._get_chapter_map(client)
                
                # Manual mapping for the bulk endpoint (simpler Ayah object without words/audio)
                grouped: Dict[int, List[Ayah]] = {}
                for v in raw_verses:
                    surah_num = int(v["verse_key"].split(":")[0])
                    ayah_num = int(v["verse_key"].split(":")[1])
                    
                    ayah = Ayah(
                        ayah_number=ayah_num,
                        surah_number=surah_num,
                        # Default/Placeholder for bulk endpoint which lacks these
                        juz=0, hizb=0, rub=0, 
                        text=v.get("text_uthmani") or v.get("text_uthmani_tajweed"),
                        text_tajweed=v.get("text_uthmani_tajweed"),
                        audio_url=None,
                        sajdah=False
                    )
                    grouped.setdefault(surah_num, []).append(ayah)

                surahs = [
                    Surah(
                        surah_number=s_num,
                        name_arabic=chapter_map[s_num]["name_arabic"],
                        name_english=chapter_map[s_num]["name_simple"],
                        revelation_type=chapter_map[s_num]["revelation_place"],
                        bismillah_pre=chapter_map[s_num]["bismillah_pre"],
                        ayahs=grouped[s_num]
                    ) for s_num in sorted(grouped.keys())
                ]

                return QuranResponse(
                    meta=QuranMeta(riwayah=riwayah, script=script, language="ar"),
                    surahs=surahs
                )
            except httpx.HTTPStatusError as e:
                logger.error(f"Full Quran fetch failed: {e}")
                raise HTTPException(status_code=e.response.status_code, detail="Failed to fetch full Quran data.")
            except Exception as e:
                logger.error(f"Error during full Quran fetch: {e}")
                raise HTTPException(status_code=500, detail="Internal API connection error during full Quran fetch.")


    async def get_surah(self, surah_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        """Fetches all verses for a specific Surah (Chapter)."""
        logger.info(f"Fetching Surah: {surah_number}.")
        async with httpx.AsyncClient(timeout=self.HTTP_TIMEOUT) as client:
            try:
                params = self._get_params(include_tajweed)
                # Fetch verses and chapter info concurrently
                v_task = client.get(f"{self.BASE_URL}/verses/by_chapter/{surah_number}", params=params)
                c_task = client.get(f"{self.BASE_URL}/chapters/{surah_number}")
                
                v_res, c_res = await asyncio.gather(v_task, c_task)
                v_res.raise_for_status()
                c_res.raise_for_status()
                
                chapter_info = c_res.json()["chapter"]
                chapter_map = {chapter_info["id"]: chapter_info}
                
                return await self._build_quran_response(v_res.json()["verses"], riwayah, script, chapter_map)
            except httpx.HTTPStatusError as e:
                logger.error(f"Surah {surah_number} fetch failed: {e}")
                raise HTTPException(status_code=e.response.status_code, detail=f"Failed to fetch Surah {surah_number} data.")
            except Exception as e:
                logger.error(f"Error during Surah {surah_number} fetch: {e}")
                raise HTTPException(status_code=500, detail="Internal API connection error.")

    async def get_ayah(self, surah_number: int, ayah_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        """Fetches a single Ayah (Verse) by Surah and Ayah number."""
        logger.info(f"Fetching Ayah: {surah_number}:{ayah_number}.")
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                params = self._get_params(include_tajweed)
                v_res = await client.get(f"{self.BASE_URL}/verses/by_key/{surah_number}:{ayah_number}", params=params)
                v_res.raise_for_status()
                
                chapter_map = await self._get_chapter_map(client)
                # The single verse endpoint returns a single verse object under 'verse'
                return await self._build_quran_response([v_res.json()["verse"]], riwayah, script, chapter_map)
            except httpx.HTTPStatusError as e:
                logger.error(f"Ayah {surah_number}:{ayah_number} fetch failed: {e}")
                raise HTTPException(status_code=e.response.status_code, detail=f"Failed to fetch Ayah {surah_number}:{ayah_number} data.")
            except Exception as e:
                logger.error(f"Error during Ayah {surah_number}:{ayah_number} fetch: {e}")
                raise HTTPException(status_code=500, detail="Internal API connection error.")

    async def get_juz(self, juz_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        """Fetches all verses for a specific Juz (Section)."""
        logger.info(f"Fetching Juz: {juz_number}.")
        async with httpx.AsyncClient(timeout=self.HTTP_TIMEOUT) as client:
            try:
                params = self._get_params(include_tajweed)
                v_res = await client.get(f"{self.BASE_URL}/verses/by_juz/{juz_number}", params=params)
                v_res.raise_for_status()
                
                chapter_map = await self._get_chapter_map(client)
                return await self._build_quran_response(
                    v_res.json()["verses"], riwayah, script, chapter_map, juz_number=juz_number
                )
            except httpx.HTTPStatusError as e:
                logger.error(f"Juz {juz_number} fetch failed: {e}")
                raise HTTPException(status_code=e.response.status_code, detail=f"Failed to fetch Juz {juz_number} data.")
            except Exception as e:
                logger.error(f"Error during Juz {juz_number} fetch: {e}")
                raise HTTPException(status_code=500, detail="Internal API connection error.")

    async def get_hizb(self, hizb_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        """Fetches all verses for a specific Hizb (Sub-section of Juz)."""
        logger.info(f"Fetching Hizb: {hizb_number}.")
        async with httpx.AsyncClient(timeout=self.HTTP_TIMEOUT) as client:
            try:
                params = self._get_params(include_tajweed)
                v_res = await client.get(f"{self.BASE_URL}/verses/by_hizb/{hizb_number}", params=params)
                v_res.raise_for_status()
                
                chapter_map = await self._get_chapter_map(client)
                return await self._build_quran_response(
                    v_res.json()["verses"], riwayah, script, chapter_map, hizb_number=hizb_number
                )
            except httpx.HTTPStatusError as e:
                logger.error(f"Hizb {hizb_number} fetch failed: {e}")
                raise HTTPException(status_code=e.response.status_code, detail=f"Failed to fetch Hizb {hizb_number} data.")
            except Exception as e:
                logger.error(f"Error during Hizb {hizb_number} fetch: {e}")
                raise HTTPException(status_code=500, detail="Internal API connection error.")

    async def get_rub(self, rub_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        """Fetches all verses for a specific Rub (Quarter of Hizb)."""
        logger.info(f"Fetching Rub: {rub_number}.")
        async with httpx.AsyncClient(timeout=self.HTTP_TIMEOUT) as client:
            try:
                params = self._get_params(include_tajweed)
                v_res = await client.get(f"{self.BASE_URL}/verses/by_rub_el_hizb/{rub_number}", params=params)
                v_res.raise_for_status()
                
                chapter_map = await self._get_chapter_map(client)
                return await self._build_quran_response(
                    v_res.json()["verses"], riwayah, script, chapter_map, rub_number=rub_number
                )
            except httpx.HTTPStatusError as e:
                logger.error(f"Rub {rub_number} fetch failed: {e}")
                raise HTTPException(status_code=e.response.status_code, detail=f"Failed to fetch Rub {rub_number} data.")
            except Exception as e:
                logger.error(f"Error during Rub {rub_number} fetch: {e}")
                raise HTTPException(status_code=500, detail="Internal API connection error.")

    async def get_page(self, page_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        """Fetch all verses on a specific Mushaf page."""
        logger.info(f"Fetching Page: {page_number}.")
        async with httpx.AsyncClient(timeout=20.0) as client:
            try:
                params = self._get_params(include_tajweed)
                v_res = await client.get(f"{self.BASE_URL}/verses/by_page/{page_number}", params=params)
                v_res.raise_for_status()
                
                chapter_map = await self._get_chapter_map(client)
                return await self._build_quran_response(
                    v_res.json()["verses"], riwayah, script, chapter_map
                )
            except httpx.HTTPStatusError as e:
                logger.error(f"Page {page_number} fetch failed: {e}")
                raise HTTPException(status_code=e.response.status_code, detail=f"Failed to fetch Page {page_number} data.")
            except Exception as e:
                logger.error(f"Error during Page {page_number} fetch: {e}")
                raise HTTPException(status_code=500, detail="Internal API connection error.")


    # --- Public Methods: Search and Resources ---

    async def list_tafsirs(self) -> List[TafsirResource]:
        """Fetches the official list of all available Tafsir resources."""
        logger.info("Listing available Tafsir resources.")
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                res = await client.get(f"{self.BASE_URL}/resources/tafsirs")
                res.raise_for_status()
                data = res.json()["tafsirs"]
                
                return [
                    TafsirResource(
                        id=t["id"],
                        name=t["name"],
                        author_name=t["author_name"],
                        language_name=t["language_name"],
                        slug=t["slug"]
                    ) for t in data
                ]
            except httpx.HTTPStatusError as e:
                logger.error(f"List Tafsirs fetch failed: {e}")
                raise HTTPException(status_code=e.response.status_code, detail="Failed to list Tafsir resources.")
            except Exception as e:
                logger.error(f"Error listing Tafsirs: {e}")
                raise HTTPException(status_code=500, detail="Internal API connection error.")

    async def get_tafsir(self, surah: int, ayah: int, tafsir_id: int) -> TafsirContent:
        """Retrieves Tafsir for a specific Ayah using a Tafsir ID."""
        verse_key = f"{surah}:{ayah}"
        logger.info(f"Fetching Tafsir ID {tafsir_id} for verse {verse_key}.")
        url = f"{self.BASE_URL}/quran/tafsirs/{tafsir_id}"
        params = {"verse_key": verse_key}

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                res = await client.get(url, params=params)
                res.raise_for_status()
                payload = res.json()
                tafsirs = payload.get("tafsirs", [])

                if not tafsirs:
                    logger.warning(f"Tafsir ID {tafsir_id} for {verse_key} not found.")
                    raise HTTPException(status_code=404, detail="Tafsir not found")

                # Strictly look for the item that matches the requested tafsir_id
                target_tafsir = next(
                    (t for t in tafsirs if t.get("resource_id") == tafsir_id), 
                    tafsirs[0] # Fallback to the first item if the strict match isn't found
                )

                return TafsirContent(
                    id=target_tafsir.get("id") or 0,
                    resource_id=target_tafsir.get("resource_id") or tafsir_id,
                    text=target_tafsir.get("text", ""),
                    resource_name=target_tafsir.get("resource_name") or f"Tafsir {tafsir_id}"
                )

            except httpx.HTTPStatusError as e:
                logger.error(f"Tafsir fetch failed for {verse_key}: {e}")
                raise HTTPException(status_code=e.response.status_code, detail="Failed to fetch Tafsir data.")
            except HTTPException as he:
                raise he
            except Exception as e:
                logger.error(f"Error during Tafsir fetch for {verse_key}: {e}", exc_info=True)
                raise HTTPException(status_code=500, detail="Internal Error fetching Tafsir.")
            
    async def search(self, query: str, page: int = 1) -> SearchResponse:
        """Search the Quran for specific keywords."""
        logger.info(f"Searching Quran for query: '{query[:50]}' (Page: {page}).")
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                params = {
                    "query": query,
                    "filter": "translations",
                    "page": page,
                    "size": 20
                }
                res = await client.get(f"{self.BASE_URL}/search", params=params)
                res.raise_for_status()
                search_data = res.json()["search"] # Use a clear variable name for the search results payload
                
                results = [
                    SearchResult(
                        verse_key=r["verse_key"],
                        verse_id=r["verse_id"],
                        text=r["text"],
                        translations=r.get("translations", [])
                    ) for r in search_data.get("results", []) # Ensure the correct source is used
                ]
                
                return SearchResponse(
                    total_results=search_data["total_results"],
                    current_page=search_data["current_page"],
                    total_pages=search_data["total_pages"],
                    results=results
                )
            except httpx.HTTPStatusError as e:
                logger.error(f"Search failed for query '{query[:20]}...': {e}")
                raise HTTPException(status_code=e.response.status_code, detail="Failed to execute search query.")
            except Exception as e:
                logger.error(f"Error during search query: {e}", exc_info=True)
                raise HTTPException(status_code=500, detail="Internal API connection error during search.")