## How to use
1. Download ffmpeg
2. Add ffmpeg \bin directory into PATH
3. Run app.py

## How to bundle
```bash
pyinstaller --onefile --noconsole --add-binary "ffmpeg.exe;." app.py
```