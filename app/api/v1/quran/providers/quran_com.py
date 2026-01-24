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
logger = logging.getLogger(__name__)

class QuranComProvider(QuranProvider):
    BASE_URL = "https://api.quran.com/api/v4"

    # --- Private Helpers ---

    def _get_params(self, include_tajweed: bool) -> Dict[str, Any]:
        """Configures API parameters to include words, translations, and audio."""
        fields = "text_uthmani,chapter_id,verse_number,juz_number,hizb_number,rub_el_hizb_number,sajdah_number,sajdah_type"
        if include_tajweed:
            fields += ",text_uthmani_tajweed"
        
        return {
            "language": "en",              # Set to English to get word translations
            "fields": fields,
            "words": True,                 # Required for word-level data
            "word_fields": "text_uthmani,audio_url",
            "word_translation": "en",      # Request English word translation
            "word_transliteration": "en",  # Request English word transliteration
            "audio": 7,                    # Reciter ID (7 = Mishary Rashid Alafasy)
        }

    def _map_ayah(self, v: Dict[str, Any]) -> Ayah:
        """Maps raw API dictionary to Ayah schema, extracting nested word data."""
        words = []
        for w in v.get("words", []):
            # API returns translation/transliteration as nested objects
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
        
        # Verse-level audio handling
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
        res = await client.get(f"{self.BASE_URL}/chapters")
        res.raise_for_status()
        chapters = res.json()["chapters"]
        return {c["id"]: c for c in chapters}

    async def _build_quran_response(
        self, 
        verses_data: List[Dict], 
        riwayah: str, 
        script: str, 
        chapter_map: Dict[int, Dict],
        juz_number: Optional[int] = None,
        hizb_number: Optional[int] = None,
        rub_number: Optional[int] = None
    ) -> QuranResponse:
        """Groups flat verse lists into Surah objects and auto-fills Meta fields."""
        
        # Auto-fill Meta fields from first verse if not explicitly provided
        if verses_data:
            first_v = verses_data[0]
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
    
    # --- Public Methods ---

    async def get_page(self, page_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        """Fetch all verses on a specific Mushaf page."""
        async with httpx.AsyncClient(timeout=20.0) as client:
            params = self._get_params(include_tajweed)
            # API endpoint for page-based fetching
            v_res = await client.get(f"{self.BASE_URL}/verses/by_page/{page_number}", params=params)
            v_res.raise_for_status()
            
            chapter_map = await self._get_chapter_map(client)
            return await self._build_quran_response(
                v_res.json()["verses"], riwayah, script, chapter_map
            )
        
    async def list_tafsirs(self) -> List[TafsirResource]:
            """Fetches the official list of all available Tafsir resources."""
            async with httpx.AsyncClient(timeout=10.0) as client:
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
            
    async def get_tafsir(self, surah: int, ayah: int, tafsir_id: int) -> TafsirContent:
        verse_key = f"{surah}:{ayah}"
        url = f"{self.BASE_URL}/quran/tafsirs/{tafsir_id}"
        params = {"verse_key": verse_key}

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                res = await client.get(url, params=params)
                res.raise_for_status()
                payload = res.json()
                tafsirs = payload.get("tafsirs", [])

                if not tafsirs:
                    raise HTTPException(status_code=404, detail="Tafsir not found")

                # --- FILTERING LOGIC ---
                # We strictly look for the item that matches your requested tafsir_id
                # This removes any "extra" data the API might have included
                target_tafsir = next(
                    (t for t in tafsirs if t.get("resource_id") == tafsir_id), 
                    tafsirs[0]
                )

                return TafsirContent(
                    id=target_tafsir.get("id") or 0,
                    resource_id=target_tafsir.get("resource_id") or tafsir_id,
                    text=target_tafsir.get("text", ""),
                    resource_name=target_tafsir.get("resource_name") or f"Tafsir {tafsir_id}"
                )

            except HTTPException as he:
                raise he
            except Exception as e:
                logger.error(f"Tafsir Error: {str(e)}")
                raise HTTPException(status_code=500, detail="Internal Error")
            
    async def search(self, query: str, page: int = 1) -> SearchResponse:
        """Search the Quran for specific keywords."""
        async with httpx.AsyncClient(timeout=15.0) as client:
            params = {
                "query": query,
                "filter": "translations",
                "page": page,
                "size": 20
            }
            res = await client.get(f"{self.BASE_URL}/search", params=params)
            res.raise_for_status()
            target_tafsir = res.json()["search"]
            
            results = [
                SearchResult(
                    verse_key=r["verse_key"],
                    verse_id=r["verse_id"],
                    text=r["text"],
                    translations=r.get("translations", [])
                ) for r in data["results"]
            ]
            
            return SearchResponse(
                total_results=data["total_results"],
                current_page=data["current_page"],
                total_pages=data["total_pages"],
                results=results
            )
        
    async def get_surah(self, surah_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        async with httpx.AsyncClient(timeout=15.0) as client:
            params = self._get_params(include_tajweed)
            v_task = client.get(f"{self.BASE_URL}/verses/by_chapter/{surah_number}", params=params)
            c_task = client.get(f"{self.BASE_URL}/chapters/{surah_number}")
            
            v_res, c_res = await asyncio.gather(v_task, c_task)
            v_res.raise_for_status()
            c_res.raise_for_status()
            
            chapter_info = c_res.json()["chapter"]
            chapter_map = {chapter_info["id"]: chapter_info}
            
            return await self._build_quran_response(v_res.json()["verses"], riwayah, script, chapter_map)

    async def get_ayah(self, surah_number: int, ayah_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        async with httpx.AsyncClient(timeout=10.0) as client:
            params = self._get_params(include_tajweed)
            v_res = await client.get(f"{self.BASE_URL}/verses/by_key/{surah_number}:{ayah_number}", params=params)
            v_res.raise_for_status()
            
            chapter_map = await self._get_chapter_map(client)
            return await self._build_quran_response([v_res.json()["verse"]], riwayah, script, chapter_map)

    async def get_juz(self, juz_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        async with httpx.AsyncClient(timeout=30.0) as client:
            params = self._get_params(include_tajweed)
            v_res = await client.get(f"{self.BASE_URL}/verses/by_juz/{juz_number}", params=params)
            v_res.raise_for_status()
            
            chapter_map = await self._get_chapter_map(client)
            return await self._build_quran_response(
                v_res.json()["verses"], riwayah, script, chapter_map, juz_number=juz_number
            )

    async def get_hizb(self, hizb_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        async with httpx.AsyncClient(timeout=30.0) as client:
            params = self._get_params(include_tajweed)
            v_res = await client.get(f"{self.BASE_URL}/verses/by_hizb/{hizb_number}", params=params)
            v_res.raise_for_status()
            
            chapter_map = await self._get_chapter_map(client)
            return await self._build_quran_response(
                v_res.json()["verses"], riwayah, script, chapter_map, hizb_number=hizb_number
            )

    async def get_rub(self, rub_number: int, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        async with httpx.AsyncClient(timeout=30.0) as client:
            params = self._get_params(include_tajweed)
            v_res = await client.get(f"{self.BASE_URL}/verses/by_rub_el_hizb/{rub_number}", params=params)
            v_res.raise_for_status()
            
            chapter_map = await self._get_chapter_map(client)
            return await self._build_quran_response(
                v_res.json()["verses"], riwayah, script, chapter_map, rub_number=rub_number
            )

    async def get_full_quran(self, riwayah: str, script: str, include_tajweed: bool) -> QuranResponse:
        """
        Full Quran fetch. 
        Note: The bulk endpoint is optimized for text and does not support full word-by-word metadata.
        """
        async with httpx.AsyncClient(timeout=60.0) as client:
            url = f"{self.BASE_URL}/quran/verses/{'uthmani_tajweed' if include_tajweed else 'uthmani'}"
            v_res = await client.get(url)
            v_res.raise_for_status()
            raw_verses = v_res.json()["verses"]
            
            chapter_map = await self._get_chapter_map(client)
            
            grouped: Dict[int, List[Ayah]] = {}
            for v in raw_verses:
                surah_num = int(v["verse_key"].split(":")[0])
                ayah_num = int(v["verse_key"].split(":")[1])
                
                ayah = Ayah(
                    ayah_number=ayah_num,
                    surah_number=surah_num,
                    juz=0, hizb=0, rub=0, # Defaults for bulk endpoint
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