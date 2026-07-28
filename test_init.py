from shrimp_ripper.computer_vision.cv_logic import PostureAnalyzer
try:
    analyzer = PostureAnalyzer()
    print("Analyzer initialized successfully")
except Exception as e:
    print(f"Error: {e}")
