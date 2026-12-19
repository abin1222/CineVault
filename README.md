# CineVault

**Intelligent footage management for filmmakers, editors, and creative teams.**

CineVault is a local-first video library. Import footage, browse visual thumbnails, search filenames and notes, add tags, and keep useful shot information beside each clip.

> MVP note: this release is a practical local-library foundation, not an AI scene-understanding system. Natural-language visual search, automatic scene detection, proxy generation, and NLE integrations are planned extensions.

## Features

- Import multiple video files into a local library.
- Generate thumbnails automatically when FFmpeg is installed.
- Read duration, resolution, codec, and frame rate using FFprobe.
- Search filenames, notes, and tags.
- Add editable tags and production notes to each clip.
- Preview video in the browser.
- View library totals for clips, storage, and duration.
- Delete a clip and its stored media.
- Responsive dark interface.

## Supported formats

MP4, MOV, M4V, MKV, AVI, WEBM, MPG, MPEG, MTS, M2TS, WMV, and 3GP.

Actual playback depends on the browser's codec support. Metadata and thumbnails depend on FFmpeg/FFprobe being installed.

## Requirements

- Python 3.10 or newer
- pip
- Optional but recommended: [FFmpeg](https://ffmpeg.org/) (includes `ffprobe`)

## Run locally

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/cinevault.git
cd cinevault
```

### 2. Create and activate a virtual environment

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. (Recommended) Install FFmpeg

Install FFmpeg and make sure both `ffmpeg` and `ffprobe` are available on your system PATH.

Check:

```bash
ffmpeg -version
ffprobe -version
```

CineVault still runs without FFmpeg, but metadata and generated thumbnails will be unavailable.

### 5. Start CineVault

```bash
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

## Configuration

The upload limit defaults to 2048 MB. Set `CINEVAULT_MAX_UPLOAD_MB` before starting the app to change it.

**Windows PowerShell**

```powershell
$env:CINEVAULT_MAX_UPLOAD_MB = "4096"
python app.py
```

**macOS / Linux**

```bash
CINEVAULT_MAX_UPLOAD_MB=4096 python app.py
```

## Project structure

```text
cinevault/
├── app.py
├── requirements.txt
├── README.md
├── LICENSE
├── .gitignore
├── templates/
│   └── index.html
├── static/
│   ├── app.js
│   └── style.css
├── uploads/
│   └── .gitkeep
├── thumbnails/
│   └── .gitkeep
└── cinevault.db          # created automatically; ignored by Git
```

## Data and privacy

- The application stores uploaded media, thumbnails, and its SQLite database locally.
- No account, cloud storage, or external AI service is required.
- Google Fonts are loaded from Google when the UI is online; the app otherwise uses fallback fonts.
- Do not expose the development server to the public internet. This MVP has no authentication, user management, or production deployment hardening.
- Back up `uploads/`, `thumbnails/`, and `cinevault.db` together if you want to preserve your library.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/clips` | List clips; optional `q` search parameter |
| POST | `/api/clips` | Upload one video using multipart field `file` |
| PATCH | `/api/clips/<id>` | Update `tags` and `notes` |
| DELETE | `/api/clips/<id>` | Delete clip and stored media |
| GET | `/api/stats` | Library totals |
| GET | `/media/<filename>` | Stream stored media |
| GET | `/thumbnails/<filename>` | Serve generated thumbnail |

## Roadmap

- [ ] Visual similarity and natural-language footage search
- [ ] Automatic scene and shot boundary detection
- [ ] Face and object detection with opt-in local models
- [ ] Proxy generation and batch transcodes
- [ ] CSV / JSON metadata export
- [ ] Premiere Pro and DaVinci Resolve workflow integrations
- [ ] Collections, favorites, and multi-drive indexing
- [ ] Duplicate detection and checksum-based media verification

## Contributing

Issues and pull requests are welcome. For substantial changes, open an issue first to discuss the proposal. Please include reproduction steps for bug reports and screenshots for UI changes.

## License

Released under the MIT License. See [LICENSE](LICENSE).
