"""Tests for clients/openmeteo.py — missing coverage paths (clients/fuel.py left with #315, P23 N56)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import httpx
import pytest

from concilium.infrastructure.clients.openmeteo import DadosClimaticosMensais, OpenMeteoClient

# ─────────────────────────────────────────────────────────────────────────────
#  Helpers — sample Open-Meteo payload
# ─────────────────────────────────────────────────────────────────────────────


def _make_payload(n_days: int = 5, prec_val: float = 12.0) -> dict:
    """Build a minimal valid Open-Meteo /v1/archive response."""
    dates = [f"2023-01-{d:02d}" for d in range(1, n_days + 1)]
    precs = [prec_val] * n_days
    return {
        "latitude": -3.75,
        "longitude": -38.58,
        "daily": {
            "time": dates,
            "precipitation_sum": precs,
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
#  OpenMeteoClient
# ─────────────────────────────────────────────────────────────────────────────


class TestOpenMeteoClient:
    def test_parse_response_valid_payload(self):
        """_parse_response() aggregates precipitation by month and ISO week."""
        payload = _make_payload(n_days=5, prec_val=12.0)
        client = OpenMeteoClient(http_client=MagicMock())
        result = client._parse_response(payload, -3.75, -38.58, 2023)

        assert isinstance(result, DadosClimaticosMensais)
        assert result.ano_referencia == 2023
        # 5 days with 12mm each → 5mm≥, 10mm≥, 20mm=0 for January
        assert result.dias_precipitacao_mensal["01"]["5mm"] == 5
        assert result.dias_precipitacao_mensal["01"]["10mm"] == 5
        assert result.dias_precipitacao_mensal["01"]["20mm"] == 0

    def test_parse_response_none_prec_skipped(self):
        """_parse_response() skips None precipitation values."""
        payload = {
            "daily": {
                "time": ["2023-01-01", "2023-01-02", "2023-01-03"],
                "precipitation_sum": [None, 25.0, None],
            }
        }
        client = OpenMeteoClient(http_client=MagicMock())
        result = client._parse_response(payload, -3.75, -38.58, 2023)
        # Only the 25mm day counts
        assert result.dias_precipitacao_mensal["01"]["20mm"] == 1
        assert result.dias_precipitacao_mensal["01"]["5mm"] == 1

    def test_parse_response_malformed_raises(self):
        """_parse_response() raises ValueError if arrays length mismatch."""
        payload = {
            "daily": {
                "time": ["2023-01-01", "2023-01-02"],
                "precipitation_sum": [5.0],  # length mismatch
            }
        }
        client = OpenMeteoClient(http_client=MagicMock())
        with pytest.raises(ValueError, match="malformada"):
            client._parse_response(payload, -3.75, -38.58, 2023)

    def test_parse_response_empty_arrays_raises(self):
        """_parse_response() raises ValueError for empty daily arrays."""
        payload = {
            "daily": {
                "time": [],
                "precipitation_sum": [],
            }
        }
        client = OpenMeteoClient(http_client=MagicMock())
        with pytest.raises(ValueError):
            client._parse_response(payload, -3.75, -38.58, 2023)

    def test_parse_response_caches_result(self):
        """_parse_response() stores result in client._cache."""
        payload = _make_payload(n_days=3, prec_val=8.0)
        client = OpenMeteoClient(http_client=MagicMock())
        result = client._parse_response(payload, -3.75, -38.58, 2023)
        cache_key = (round(-3.75, 4), round(-38.58, 4), 2023)
        assert cache_key in client._cache
        assert client._cache[cache_key] is result

    def test_parse_response_semanal_keys(self):
        """_parse_response() populates dias_precipitacao_semanal with ISO week keys."""
        payload = _make_payload(n_days=7, prec_val=6.0)
        client = OpenMeteoClient(http_client=MagicMock())
        result = client._parse_response(payload, -3.75, -38.58, 2023)
        # Should have at least one week key
        assert len(result.dias_precipitacao_semanal) >= 1
        # All keys should match pattern YYYY-Www
        for key in result.dias_precipitacao_semanal:
            assert "-W" in key

    def test_fetch_dados_anuais_cache_hit(self):
        """fetch_dados_anuais() returns cached result without HTTP call."""
        client = OpenMeteoClient(http_client=MagicMock())
        # Pre-populate cache
        cached = DadosClimaticosMensais(
            latitude=-3.75,
            longitude=-38.58,
            ano_referencia=2023,
        )
        client._cache[(round(-3.75, 4), round(-38.58, 4), 2023)] = cached
        result = client.fetch_dados_anuais(-3.75, -38.58, 2023)
        assert result is cached
        client._http.get.assert_not_called()

    def test_fetch_dados_anuais_http_call(self):
        """fetch_dados_anuais() makes HTTP GET and parses response."""
        from pathlib import Path

        payload = _make_payload(n_days=31, prec_val=3.0)

        mock_http = MagicMock()
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = payload
        mock_http.get.return_value = mock_response

        with patch.object(
            OpenMeteoClient, "_disk_cache_path", return_value=Path("/nonexistent/__test_no_cache__.json")
        ):
            client = OpenMeteoClient(http_client=mock_http)
            result = client.fetch_dados_anuais(-3.75, -38.58, 2023)
        assert isinstance(result, DadosClimaticosMensais)
        assert result.ano_referencia == 2023
        mock_http.get.assert_called_once()

    def test_fetch_dados_anuais_stale_disk_cache_refetches(self, tmp_path):
        """Cache em disco expirado (age >= TTL) -> ignora e busca da API."""
        import time

        from concilium.infrastructure.clients.openmeteo import _CLIMATE_CACHE_TTL

        cached = DadosClimaticosMensais(latitude=-3.75, longitude=-38.58, ano_referencia=2023)
        cache_path = tmp_path / "stale_cache.json"
        cache_path.write_text(cached.model_dump_json(), encoding="utf-8")
        # Torna o arquivo mais velho que o TTL.
        stale_mtime = time.time() - _CLIMATE_CACHE_TTL - 3600
        import os

        os.utime(cache_path, (stale_mtime, stale_mtime))

        payload = _make_payload(n_days=31, prec_val=3.0)
        mock_http = MagicMock()
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = payload
        mock_http.get.return_value = mock_response

        with patch.object(OpenMeteoClient, "_disk_cache_path", return_value=cache_path):
            client = OpenMeteoClient(http_client=mock_http)
            result = client.fetch_dados_anuais(-3.75, -38.58, 2023)

        assert isinstance(result, DadosClimaticosMensais)
        mock_http.get.assert_called_once()

    def test_fetch_dados_anuais_corrupt_disk_cache_refetches(self, tmp_path):
        """Cache em disco corrompido -> exceção capturada, busca da API normalmente."""
        cache_path = tmp_path / "corrupt_cache.json"
        cache_path.write_text("NOT VALID JSON {{{", encoding="utf-8")

        payload = _make_payload(n_days=31, prec_val=3.0)
        mock_http = MagicMock()
        mock_response = MagicMock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = payload
        mock_http.get.return_value = mock_response

        with patch.object(OpenMeteoClient, "_disk_cache_path", return_value=cache_path):
            client = OpenMeteoClient(http_client=mock_http)
            result = client.fetch_dados_anuais(-3.75, -38.58, 2023)

        assert isinstance(result, DadosClimaticosMensais)
        mock_http.get.assert_called_once()

    def test_fetch_dados_anuais_http_error_propagates(self):
        """fetch_dados_anuais() propagates HTTP errors."""
        from pathlib import Path

        mock_http = MagicMock()
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "404", request=MagicMock(), response=MagicMock()
        )
        mock_http.get.return_value = mock_response

        with patch.object(
            OpenMeteoClient, "_disk_cache_path", return_value=Path("/nonexistent/__test_no_cache__.json")
        ):
            client = OpenMeteoClient(http_client=mock_http)
            with pytest.raises(httpx.HTTPStatusError):
                client.fetch_dados_anuais(-3.75, -38.58, 2023)

    def test_parse_response_threshold_buckets(self):
        """Each precipitation day increments correct threshold buckets."""
        # 3mm: no bucket; 7mm: 5mm only; 11mm: 5mm+10mm; 25mm: all 3
        payload = {
            "daily": {
                "time": ["2023-03-01", "2023-03-02", "2023-03-03", "2023-03-04"],
                "precipitation_sum": [3.0, 7.0, 11.0, 25.0],
            }
        }
        client = OpenMeteoClient(http_client=MagicMock())
        result = client._parse_response(payload, 0.0, 0.0, 2023)
        m = result.dias_precipitacao_mensal["03"]
        assert m["5mm"] == 3  # 7, 11, 25
        assert m["10mm"] == 2  # 11, 25
        assert m["20mm"] == 1  # 25

    def test_dados_climaticos_model_defaults(self):
        """DadosClimaticosMensais has expected default values."""
        d = DadosClimaticosMensais(latitude=0.0, longitude=0.0, ano_referencia=2023)
        assert d.fonte == "open-meteo"
        assert d.dias_precipitacao_mensal == {}
        assert d.dias_precipitacao_semanal == {}
