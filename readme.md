## How to use
1. Download ffmpeg
2. Add ffmpeg \bin directory into PATH
3. Run app.py

## Setup
### 1. Create environment
```bash
python -m venv venv
```

### 2. Activate environment
```bash
venv\Scripts\Activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run app
```bash
python app.py
```

## How to bundle
```bash
pyinstaller --onefile --noconsole --add-binary "ffmpeg.exe;." app.py
```