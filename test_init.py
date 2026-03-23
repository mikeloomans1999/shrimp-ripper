from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer


def test_posture_analyzer_initialization():
    """Test that the PostureAnalyzer can be initialized without errors."""
    analyzer = PostureAnalyzer()
    assert analyzer is not None
    print("Analyzer initialized successfully")
