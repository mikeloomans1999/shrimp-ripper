# AGENTS.md - Shrimp Ripper Development Guide

## Project Overview
Shrimp Ripper is a posture monitoring application that uses MediaPipe's Pose Landmarker to track user posture and provide health reminders. The application is built with Python, CustomTkinter, and OpenCV.

## Build, Lint, and Test Commands

### Installation
```bash
# Install dependencies using Poetry
poetry install

# Or install from requirements.txt
pip install -r installation/requirements.txt
```

### Running the Application
```bash
# Development mode
python main.py

# Production mode (using Poetry)
poetry run ShrimpRipper

# Or using the packaged executable
./dist/Shrimp Ripper
```

### Building Standalone Executable
```bash
# Install PyInstaller
pip install pyinstaller

# Build using the spec file (includes all dependencies)
pyinstaller main.spec

# Output will be in dist/ directory
```

### Testing
```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_cv_logic.py

# Run tests with verbose output
pytest -v

# Run tests with coverage
pytest --cov=shrimp_ripper
```

### Linting and Formatting
```bash
# Run black for formatting
black shrimp_ripper/

# Run flake8 for linting
flake8 shrimp_ripper/

# Run mypy for type checking
mypy shrimp_ripper/

# Run all checks
black shrimp_ripper/ && flake8 shrimp_ripper/ && mypy shrimp_ripper/
```

## Code Style Guidelines

### General Principles
- Follow PEP 8 style guide
- Use type hints for all functions and methods
- Write clear, concise, and maintainable code
- Include meaningful docstrings for all public functions

### Imports
```python
# Standard library imports first
import os
import sys

# Third-party imports next
import cv2
import numpy as np
import mediapipe as mp

# Local application imports last
from shrimp_ripper.utils import get_resource_path
```

### Naming Conventions
- Use snake_case for function and variable names
- Use PascalCase for class names
- Use ALL_CAPS for constants
- Use descriptive names (e.g., `camera_index` instead of `ci`)

### Error Handling
- Use specific exceptions rather than generic ones
- Log errors with appropriate context
- Handle exceptions gracefully in GUI code
- Provide user-friendly error messages

### Type Hints
```python
from typing import List, Dict, Optional, Tuple

def analyze_posture(frame: np.ndarray) -> Tuple[bool, float]:
    """Analyzes posture and returns health status and score."""
    ...
```

### Docstrings
```python
def calculate_score(landmarks: List[mp.solutions.pose.PoseLandmark]) -> float:
    """
    Calculate posture score based on MediaPipe landmarks.
    
    Args:
        landmarks: List of PoseLandmark objects from MediaPipe
        
    Returns:
        float: Posture score between 0.0 and 1.0
    """
    ...
```

### MediaPipe Integration
- Always use `get_resource_path()` for model files
- Handle MediaPipe initialization errors gracefully
- Implement fallback mechanisms for model loading failures
- Cache detector instances when possible

### GUI Development
- Use CustomTkinter for consistent UI
- Follow the existing UI patterns in the codebase
- Use constants for colors and styling
- Implement proper window lifecycle management

### Database Operations
- Use the database module for all SQLite operations
- Handle database connections properly
- Implement error handling for database operations
- Use parameterized queries to prevent SQL injection

## Project Structure

```
/Shrimp Ripper
├── shrimp_ripper/
│   ├── computer_vision/    # CV logic with MediaPipe Pose
│   ├── database/          # SQLite storage & statistics
│   ├── eyes/              # Health reminder management
│   ├── gui/               # CustomTkinter interface & frames
│   ├── models/            # ML Models (.task files)
│   └── fonts/             # TrueType fonts (.ttf)
├── main.py               # Entry point
├── main.spec             # PyInstaller configuration
└── ...
```

## MediaPipe Model Files
The application requires the following MediaPipe model files (located in `shrimp_ripper/models/`):
- `pose_landmarker.task` - Primary posture detection model
- `face_landmarker.task` - Optional face detection model

These files must be included in the `shrimp_ripper/models/` directory and packaged with the application.

## PyInstaller Configuration
The `main.spec` file has been updated to include data files:

```python
a = Analysis(
    ['shrimp_ripper/main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('shrimp_ripper/models/pose_landmarker.task', 'shrimp_ripper/models/'),
        ('shrimp_ripper/models/face_landmarker.task', 'shrimp_ripper/models/'),
    ],
    hiddenimports=['geemap'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
```

## Development Workflow
1. Make changes in feature branches
2. Write tests for new functionality
3. Run linting and formatting checks
4. Update documentation as needed
5. Create pull requests for review
6. Merge to main after approval

## Troubleshooting Common Issues

### MediaPipe FileNotFoundError
If you encounter `FileNotFoundError` for MediaPipe models:
1. Ensure `pose_landmarker.task` is in `shrimp_ripper/models/`
2. Run `pyinstaller main.spec` to rebuild with proper data inclusion
3. Check that the packaged executable includes the model files

### GUI Crashes
- Ensure all GUI operations are performed in the main thread
- Handle exceptions in GUI callbacks
- Use proper window protocol for cleanup

### Database Issues
- Verify database connections are properly closed
- Check for database file permissions
- Ensure proper error handling for database operations

## Contributing Guidelines
- Follow the existing code style and patterns
- Write comprehensive tests for new features
- Update documentation when making significant changes
- Use meaningful commit messages
- Reference issues in pull requests

## Contact
For questions or support, please open an issue on the GitLab repository.