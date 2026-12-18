import pytest


@pytest.fixture
def privacy_cfg(tmp_path):
    from privacyvision.config import PrivacyCfg

    return PrivacyCfg(clips_dir=str(tmp_path / "clips"), pre_event_s=1, post_event_s=1)
