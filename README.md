# Shrimp Ripper

```text
⠀⠀⠀⠀⠘⠒⠖⠲⠒⠖⠲⠒⠖⠲⠒⠖⠲⢤⣀⠀
⠀⠀⠀⣀⣴⠦⠠⣤⠤⠤⠤⠤⠤⠤⠤⠤⠤⣤⠈⣆
⠀⣰⡾⠋⠀⠀⠀⣻⠀⠀⠀⠀⣖⣳⠀⠀⠀⣽⠀⣸
⣰⠏⠖⣀⠀⠀⠀⣯⠀⠀⠀⠀⠀⠀⠀⠀⣰⢃⡴⠃
⡇⠀⠀⠈⣳⣄⢀⡽⢤⡤⢤⡤⣤⠤⠔⠚⠉⠁⠀⠀
⢭⣀⣀⡀⢠⠎⠛⠀⠀⠀⡎⠱⡌⢢⠀⠀⠀⠀⠀⠀
⣽⠀⠀⠀⣇⠀⠀⠀⠀⠀⠇⠀⠇⠸⠀⠀⠀⠀⠀⠀
⢻⣦⡠⠐⣇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠈⠳⣎⠙⠢⣄⠀⠀⢀⣤⠴⡶⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠈⠓⠶⠤⣉⣹⣁⣀⣋⣧⠀⠀⠀⠀⠀⠀⠀
```

Programmers have this weird tendency to transform into troglodytes the moment a hard problem is presented.
You will crane your neck forward, press your face to the screen, and stare at your code hoping to gain some deeper insight. 
The only thing you gain is a messed-up neck and a Quasimodo-like appearance. 
This program recognizes when you are compromising your posture, gives you an alert, and provides a way to track your progress over time.

## Overview behind the methods

Shrimp Ripper uses MediaPipe's Pose Landmarker (Lite model) to monitor your upper body posture in real-time. It calculates a posture score based on three main metrics:

1. **Leaning Forward**: Measured using eye width normalized by shoulder width, making the result less sensitive to camera distance and resolution.
2. **Looking Down**: Measured by the angle between your nose tip and the midpoint of your eyes. Looking down excessively for long periods is a common cause of neck strain.
3. **Neck Craning (Protrusion)**: A sophisticated metric that compares the relative Z-depth (forward/backward) of your eyes against your shoulders. This distinguishes between moving your whole body forward and jutting your neck out (craning).

### Rest Mode
When the camera cannot detect your eyes (e.g., you stepped away from your desk), the application enters **Rest Mode**:
- **CPU Savings**: The processing frequency is reduced significantly (0.2 FPS).
- **Smart Scoring**: It pauses both the live average and database recording instead of treating an absent user as perfect posture.

### Recognition stability

- Calibration uses the median of multiple high-confidence frames and rejects an unstable pose.
- Posture metrics are smoothed over time to reduce one-frame spikes.
- Alert hysteresis prevents repeated good/bad transitions near the configured threshold.
- Live warnings identify the dominant issue: leaning forward, looking down, neck craning, or the chin drifting toward the chest.
- The optional Face Landmarker samples the chin at 2 FPS and normalizes its distance to the shoulders. Pose Lite remains the primary detector if the chin signal is unavailable.

## Project Structure

```text
/Shrimp Ripper
  ├── shrimp_ripper/
  │   ├── computer_vision/ # CV logic with MediaPipe Pose
  │   ├── database/        # SQLite storage & statistics
  │   ├── eyes/            # Health reminder management
  │   └── gui/             # CustomTkinter interface & frames
  ├── pose_landmarker.task # ML Model
  ├── face_landmarker.task # Optional low-frequency chin detection model
  ├── main.py              # Entry point
  └── ...
```

## Installation

1. **Install dependencies**:
   ```bash
   pip install -r installation/requirements.txt
   ```
2. **Model File**: Ensure `pose_landmarker.task` is in the project root.
3. **Run the application**:
   ```bash
   python main.py
   ```

## Packaging

To package Shrimp Ripper into a standalone executable:

1. **Install PyInstaller**:
   ```bash
   pip install pyinstaller
   ```
2. **Build using the provided spec file**:
   ```bash
   pyinstaller --clean --noconfirm main.spec
   ```

   Launch the resulting binary at `dist/Shrimp Ripper/Shrimp Ripper`. Do not use
   `dist/main`; that artifact is produced when PyInstaller bypasses the spec
   file and therefore misses Shrimp Ripper's bundled models, icon, and metadata.
3. **Output**: The executable will be generated in the `dist/` folder.

### Linux application icon

Linux desktops need a launcher entry to associate a packaged Tk window with its
name and icon. After building, install the per-user launcher and then start the
app from your application menu:

```bash
./installation/install-linux.sh
```

To register a binary in another location, pass its path to the script. Keep the
binary at that location afterward because the launcher points to it.

PyInstaller cannot embed an icon in a Linux ELF executable. The spec therefore
uses its `icon` option only on Windows and macOS; Linux gets the same icon from
the desktop launcher installed above.

> **Note on MediaPipe**: MediaPipe uses dynamic loading for its C++ bindings. The `main.spec` file uses `collect_all` to ensure these dependencies are correctly included. Without this, you may encounter `ModuleNotFoundError: No module named 'mediapipe.tasks.c'`.

## Key Features

- **Active Feed**: Real-time visualization of pose landmarks and posture score.
- **Health Reminders**: Periodic alerts to drink water, stretch, or look away from the screen. Fully customizable phrases and intervals.
- **Dashboard**:
    - **Summary Statistics**: Total usage hours, average score, and time spent in good vs. bad posture.
    - **Posture Over Time**: A scrollable bar plot showing your performance across minutes, hours, or days.
    - **Score Distribution**: A frequency graph showing how much time you spend at various posture levels.
- **Calibrated Baseline**: Set your ideal posture as the reference point for all measurements.

## Usage

1. **Calibrate**: Sit in your ideal, comfortable posture and click **Calibrate ideal posture** in the Settings.
2. **Start Tracking**: Click **Start Tracking** in the Active Feed.
3. **Adjust Sensitivity**: Use the **Threshold** slider to define what counts as "bad" posture for you.
4. **Manage Reminders**: Go to the **Health Reminders** tab to enable/disable specific prompts or add your own.

## Roadmap
1. Initial project focused on leaning forward detection. (Completed)
2. Added feature to determine if looking too far down. (Completed)
3. Switched to Pose Landmarker for neck craning detection. (Completed)
4. Implemented detailed statistics and health reminders. (Completed)

## License
Apache 2.0
