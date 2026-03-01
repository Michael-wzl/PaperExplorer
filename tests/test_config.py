"""
Tests for configuration system.
"""

from paperexplorer.config import Settings, LLMSettings, OutputSettings


class TestSettings:
    def test_default_llm_settings(self):
        s = LLMSettings(api_key="test")
        # Defaults reflect the project's preferred provider (qwen/DashScope)
        assert s.provider == "qwen"
        assert s.model == "qwen-plus"
        assert s.temperature == 0.3

    def test_default_output_settings(self):
        s = OutputSettings()
        assert s.language == "中文"

    def test_settings_aggregate(self):
        s = Settings()
        assert s.llm is not None
        assert s.output is not None
        assert s.daily_push is not None
