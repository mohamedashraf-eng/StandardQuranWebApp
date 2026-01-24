from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class AyahTajweed(BaseModel):
    """
    Used if parsing structured tajweed data. 
    Note: Quran.com usually provides tajweed as a string with XML tags.
    """
    rule: str
    start: int
    end: int

class TafsirResource(BaseModel):
    id: int
    name: str
    author_name: str
    language_name: str
    slug: str
    
class TafsirContent(BaseModel):
    id: int
    resource_id: int
    text: str
    resource_name: str

class SearchResult(BaseModel):
    verse_key: str
    verse_id: int
    text: str
    translations: List[Dict[str, Any]]

class SearchResponse(BaseModel):
    total_results: int
    current_page: int
    total_pages: int

class Word(BaseModel):
    id: int
    position: int
    text: str
    translation: Optional[str] = None
    transliteration: Optional[str] = None
    audio_url: Optional[str] = None

class Ayah(BaseModel):
    ayah_number: int
    surah_number: int
    juz: int
    hizb: int
    rub: int

    text: str
    text_tajweed: Optional[str] = None

    words: Optional[List[Word]] = None
    audio_url: Optional[str] = None
    sajdah: bool = False
    sajdah_number: Optional[int] = None
    sajdah_type: Optional[str] = None  # 'recommended' or 'obligatory'
    tafsir: Optional[TafsirContent] = None

class Surah(BaseModel):
    surah_number: int
    name_arabic: str
    name_english: str
    revelation_type: str
    bismillah_pre: bool = True             # Standardizing this
    ayahs: List[Ayah]


class QuranMeta(BaseModel):
    riwayah: str
    script: str
    language: str
    # Added fields to identify what the response represents
    juz_number: Optional[int] = None
    hizb_number: Optional[int] = None
    rub_number: Optional[int] = None


class QuranResponse(BaseModel):
    meta: QuranMeta
    surahs: List[Surah]


class JuzInfo(BaseModel):
    id: int
    juz_number: int
    verse_mapping: dict  # e.g., {"1": "1-7", "2": "1-141"}
    first_verse_id: int
    last_verse_id: int


class ChapterInfo(BaseModel):
    """Schema for general surah information (used for the Surah list)"""
    id: int
    revelation_place: str
    revelation_order: int
    bismillah_pre: bool
    name_simple: str
    name_complex: str
    name_arabic: str
    verses_count: int
    pages: List[int]