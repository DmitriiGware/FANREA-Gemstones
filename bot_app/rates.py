from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import aiohttp


@dataclass(frozen=True)
class RateInfo:
    value: float
    source: str
    updated_at: str


class RateProvider:
    BANKIROS_SBER_URL = "https://bankiros.ru/bank/sberbank/currency"
    CBR_URL = "https://www.cbr.ru/scripts/XML_daily.asp"

    def __init__(
        self,
        default_rate: float,
        sber_rate_url: str | None = None,
        manual_sber_rate: float | None = None,
    ) -> None:
        self.default_rate = default_rate
        self.sber_rate_url = sber_rate_url
        self.manual_sber_rate = manual_sber_rate

    async def get_usd_rub(self) -> RateInfo:
        if self.manual_sber_rate:
            return self._rate(self.manual_sber_rate, "SBER_USD_RUB_RATE из .env")

        if self.sber_rate_url:
            fetched = await self._fetch_rate_from_url(self.sber_rate_url, "Sber URL")
            if fetched:
                return fetched

        fetched = await self._fetch_rate_from_url(
            self.BANKIROS_SBER_URL,
            "Bankiros: курсы СберБанка",
        )
        if fetched:
            return fetched

        cbr = await self._fetch_cbr_rate()
        if cbr:
            return cbr

        return self._rate(self.default_rate, "DEFAULT_USD_RUB_RATE из .env")

    async def _fetch_rate_from_url(self, url: str, source: str) -> RateInfo | None:
        try:
            text = await self._download_text(url)
            value = self._parse_json_rate(text) or self._parse_text_rate(text)
            if value:
                return self._rate(value, source)
        except Exception:
            return None
        return None

    async def _fetch_cbr_rate(self) -> RateInfo | None:
        try:
            text = await self._download_text(self.CBR_URL)
            root = ET.fromstring(text)
            for valute in root.findall("Valute"):
                char_code = valute.findtext("CharCode")
                if char_code == "USD":
                    raw_value = valute.findtext("Value", "0").replace(",", ".")
                    nominal = float(valute.findtext("Nominal", "1"))
                    return self._rate(float(raw_value) / nominal, "ЦБ РФ fallback")
        except Exception:
            return None
        return None

    async def _download_text(self, url: str) -> str:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0 Safari/537.36"
            ),
            "Accept": "text/html,application/json,application/xml;q=0.9,*/*;q=0.8",
        }
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as resp:
                if resp.status >= 400:
                    return ""
                return await resp.text()

    def _parse_json_rate(self, text: str) -> float | None:
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            return None

        candidates: list[float] = []

        def walk(value: Any, key_hint: str = "") -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    walk(item, str(key).lower())
            elif isinstance(value, list):
                for item in value:
                    walk(item, key_hint)
            elif isinstance(value, (int, float)):
                if any(word in key_hint for word in ("sell", "sale", "rate", "value")):
                    candidates.append(float(value))
            elif isinstance(value, str):
                normalized = value.replace(",", ".")
                if re.fullmatch(r"\d{2,3}\.\d{1,4}", normalized):
                    candidates.append(float(normalized))

        walk(payload)
        return self._choose_reasonable_rate(candidates)

    def _parse_text_rate(self, text: str) -> float | None:
        clean = re.sub(r"\s+", " ", text)
        usd_window_match = re.search(r"USD.{0,500}", clean, flags=re.IGNORECASE)
        search_area = usd_window_match.group(0) if usd_window_match else clean
        candidates = [
            float(match.replace(",", "."))
            for match in re.findall(r"\b\d{2,3}[,.]\d{1,4}\b", search_area)
        ]
        return self._choose_reasonable_rate(candidates)

    def _choose_reasonable_rate(self, candidates: list[float]) -> float | None:
        reasonable = [value for value in candidates if 40 <= value <= 200]
        if not reasonable:
            return None
        return max(reasonable)

    def _rate(self, value: float, source: str) -> RateInfo:
        return RateInfo(
            value=round(value, 4),
            source=source,
            updated_at=datetime.now().replace(microsecond=0).isoformat(),
        )
