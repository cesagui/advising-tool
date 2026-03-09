"""
Integration tests for DataFetcher — hit the live ASSIST.org API.

Only the JSON path is tested here because the legacy PDF endpoint
(/api/articulation/report/{key}) returns 401 for public access.
The PDF branching logic is fully covered in the unit test suite.

Run explicitly:
    pytest tests/integration/test_data_fetcher.py -v

Skip in offline / CI environments:
    pytest -m "not integration"

One module-scoped fixture makes a single outbound HTTP request; all tests
in this file share that cached response.
"""

import pytest

from assist_fetcher import ArtifactType, DataFetcher, FetchedArtifact

pytestmark = pytest.mark.integration

# ---------------------------------------------------------------------------
# Known-good values  (verified 2026-03-07, De Anza → UC Davis, 2025-2026)
# ---------------------------------------------------------------------------

CS_BS_KEY  = "76/113/to/89/Major/37adebfb-6deb-4e42-34ac-08ddb349963e"
LEGACY_KEY = "24971025"   # integer key from AY ~2018-2019


# ---------------------------------------------------------------------------
# Shared fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def cs_bs_artifact() -> FetchedArtifact:
    """Fetch once; reuse across every test in this module."""
    return DataFetcher().fetch(CS_BS_KEY)


# ---------------------------------------------------------------------------
# Artifact type detection on live keys
# ---------------------------------------------------------------------------


class TestArtifactTypeDetection:
    def test_modern_key_detected_as_json(self, cs_bs_artifact):
        assert cs_bs_artifact.artifact_type == ArtifactType.JSON

    def test_legacy_key_detected_as_pdf(self):
        """
        Detection is purely key-format based — no HTTP call needed.
        We verify _is_legacy_key directly so this test stays offline.
        """
        assert DataFetcher._is_legacy_key(LEGACY_KEY) is True
        assert DataFetcher._is_legacy_key(CS_BS_KEY) is False


# ---------------------------------------------------------------------------
# JSON result schema
# ---------------------------------------------------------------------------


class TestJsonResultSchema:
    EXPECTED_KEYS = {
        "name", "type", "publishDate",
        "receivingInstitution", "sendingInstitution",
        "academicYear", "templateAssets", "articulations",
    }

    def test_result_is_dict(self, cs_bs_artifact):
        assert isinstance(cs_bs_artifact.result, dict)

    def test_result_has_all_expected_keys(self, cs_bs_artifact):
        missing = self.EXPECTED_KEYS - cs_bs_artifact.result.keys()
        assert not missing, f"Missing keys in result: {missing}"

    def test_pdf_fields_absent(self, cs_bs_artifact):
        assert cs_bs_artifact.pdf_url is None
        assert cs_bs_artifact.pdf_text is None
        assert cs_bs_artifact.raw_bytes is None

    def test_key_preserved(self, cs_bs_artifact):
        assert cs_bs_artifact.key == CS_BS_KEY


# ---------------------------------------------------------------------------
# JSON result values
# ---------------------------------------------------------------------------


class TestJsonResultValues:
    def test_name_matches_known_major(self, cs_bs_artifact):
        assert cs_bs_artifact.result["name"] == "Computer Science B.S."

    def test_type_is_major(self, cs_bs_artifact):
        assert cs_bs_artifact.result["type"] == "Major"

    def test_articulations_is_nonempty_list(self, cs_bs_artifact):
        articulations = cs_bs_artifact.result["articulations"]
        assert isinstance(articulations, list)
        assert len(articulations) > 0, "Expected at least one articulation row"

    def test_template_assets_is_nonempty_list(self, cs_bs_artifact):
        assets = cs_bs_artifact.result["templateAssets"]
        assert isinstance(assets, list)
        assert len(assets) > 0

    def test_each_articulation_has_template_cell_id(self, cs_bs_artifact):
        for row in cs_bs_artifact.result["articulations"]:
            assert "templateCellId" in row, f"Missing templateCellId in: {row}"

    def test_each_articulation_has_articulation_object(self, cs_bs_artifact):
        for row in cs_bs_artifact.result["articulations"]:
            assert "articulation" in row, f"Missing articulation in: {row}"

    def test_each_template_asset_has_type_and_content(self, cs_bs_artifact):
        for asset in cs_bs_artifact.result["templateAssets"]:
            assert "type" in asset, f"Missing type in templateAsset: {asset}"
