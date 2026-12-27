# Cross-Platform Installation Guide (macOS, Windows, Linux)

Complete setup instructions for every local tool, Python package, scientific renderer, CLI, and MCP integration used by the **video-growth-engine** skill.

After installing, verify your machine in one command:
```bash
python3 skills/video-growth-engine/scripts/00_check_environment.py
```

---

## Tool Inventory at a Glance

| Tool | Required? | Purpose in Pipeline |
|---|---|---|
| **FFmpeg & FFprobe** (v6–8+, H.264 + AAC) | **Required** | Audio extraction (`16 kHz` WAV), silence detection, clean cut editing, `-14 LUFS` loudnorm, insert compositing, 4:5 & 9:16 Shorts rendering |
| **Python 3.10+** (`Pillow`, `numpy`) | **Required** | Video overlays, karaoke captions, `R²` superscript rendering, QA contact sheets, schedule generation & verification |
| **Local Whisper ASR** (`faster-whisper` or `openai-whisper`) | **Required** | Local word-level timestamp transcription (`raw_transcript.srt` + `raw_words.json`) |
| **Git & GitHub CLI (`gh`)** | Recommended | Repo/skill installation, versioning, and sharing |
| **RDKit** (`rdkit`) | Optional *(Biotech/Chem)* | 2D chemical structure PNGs, Bemis-Murcko scaffolds, Morgan fingerprints, Tanimoto similarity |
| **Open-Source PyMOL** (`pymol-open-source` via `conda-forge`) | Optional *(Biotech/Chem)* | Watermark-free ray-traced 3D molecular PNGs (**do NOT use expired evaluation PyMOL** — it stamps watermarks) |
| **`curl` + DataForSEO API** | Optional *(SEO/AEO)* | Live YouTube & Search keyword volume and trend research |
| **WPVibe MCP** | Optional *(WordPress)* | Check, draft/create, or edit company blog posts with responsive `16:9` embed + `VideoObject` schema + cache flush |
| **Agent Browser & Image Generator** | Required *(Agent built-in)* | Multi-channel posting, live desktop/mobile visual QA, 4-option high-CTR thumbnails |

---

## 1. macOS (Apple Silicon & Intel)

### Core Tools (FFmpeg, Python, Git, GitHub CLI)
```bash
# Install Homebrew if not present: https://brew.sh
brew install ffmpeg python git gh
```

### Core Python Packages (`Pillow`, `numpy`)
```bash
python3 -m pip install --upgrade pip pillow numpy
# Optional if you prefer config.yaml instead of config.json:
python3 -m pip install pyyaml
```

### Local Whisper ASR (`faster-whisper` recommended — fast on CPU/Apple Silicon)
Create a dedicated virtual environment so ASR dependencies stay isolated:
```bash
python3 -m venv ~/.venvs/vge-asr
source ~/.venvs/vge-asr/bin/activate
pip install --upgrade pip faster-whisper
# Optional alternative (OpenAI CLI):
# pip install openai-whisper
deactivate
```
Pass `--whisper-python ~/.venvs/vge-asr/bin/python` to `01_ingest_and_transcribe.py` (or activate the venv before running).

### Optional: Biotech / Chemistry Visuals (RDKit + Watermark-Free Open-Source PyMOL)
```bash
# 2D molecules (RDKit)
python3 -m pip install rdkit

# 3D molecules (Open-Source PyMOL via micromamba / conda-forge — NEVER evaluation PyMOL)
brew install micromamba
micromamba create -y -n pymol-oss -c conda-forge pymol-open-source rdkit pillow numpy
# Test watermark-free CLI:
micromamba run -n pymol-oss pymol --version
```

### Optional: DataForSEO Credentials (macOS Keychain)
```bash
security add-generic-password -a "$USER" -s "vge-dataforseo-login" -w "YOUR_LOGIN" -U
security add-generic-password -a "$USER" -s "vge-dataforseo-password" -w "YOUR_PASSWORD" -U
```

### Install the Skill on macOS
```bash
chmod +x install.sh
./install.sh
```

---

## 2. Windows (Windows 10 / 11 — PowerShell)

Open **PowerShell** (non-admin is fine for `winget` user installs, or Run as Administrator if prompted).

### Core Tools (FFmpeg, Python, Git, GitHub CLI)
```powershell
winget install --id Gyan.FFmpeg -e
winget install --id Python.Python.3.12 -e
winget install --id Git.Git -e
winget install --id GitHub.cli -e
```
Restart PowerShell so `ffmpeg`, `ffprobe`, `python`, `git`, and `gh` appear on `PATH`. Verify:
```powershell
ffmpeg -version
python --version
```

### Core Python Packages (`Pillow`, `numpy`)
```powershell
python -m pip install --upgrade pip pillow numpy
# Optional if you prefer config.yaml over config.json:
python -m pip install pyyaml
```

### Local Whisper ASR (`faster-whisper` recommended)
```powershell
python -m venv "$HOME\.venvs\vge-asr"
& "$HOME\.venvs\vge-asr\Scripts\Activate.ps1"
pip install --upgrade pip faster-whisper
# For NVIDIA CUDA GPUs, also install CUDA-enabled PyTorch / cuBLAS per faster-whisper docs.
deactivate
```
Run Stage 1A with `--whisper-python "$HOME\.venvs\vge-asr\Scripts\python.exe"`.

### Optional: Biotech / Chemistry Visuals (RDKit + Watermark-Free Open-Source PyMOL)
```powershell
# 2D molecules
python -m pip install rdkit

# 3D molecules (Open-Source PyMOL via Miniforge / conda-forge)
winget install --id CondaForge.Miniforge3 -e
# Restart Miniforge Prompt, then run:
conda create -y -n pymol-oss -c conda-forge pymol-open-source rdkit pillow numpy
conda run -n pymol-oss pymol --version
```

### Optional: DataForSEO Credentials (Windows Environment / Credential Store)
Store secrets in a gitignored `.env` file or Windows user environment variables (never commit to git):
```powershell
[Environment]::SetEnvironmentVariable("DATAFORSEO_LOGIN", "YOUR_LOGIN", "User")
[Environment]::SetEnvironmentVariable("DATAFORSEO_PASSWORD", "YOUR_PASSWORD", "User")
```

### Install the Skill on Windows
```powershell
.\install.ps1
```

---

## 3. Linux (Ubuntu / Debian, Fedora, Arch)

### Core Tools (FFmpeg, Python, Git, GitHub CLI, Fonts)

**Ubuntu / Debian:**
```bash
sudo apt-get update
sudo apt-get install -y ffmpeg python3 python3-venv python3-pip git curl gh fonts-dejavu-core
```
*(If `gh` is not in default apt repos, follow https://github.com/cli/cli/blob/trunk/docs/install_linux.md.)*

**Fedora:**
```bash
sudo dnf install -y ffmpeg python3 python3-pip git curl gh dejavu-sans-fonts
```
*(Enable RPM Fusion if `ffmpeg` with `libx264` is needed.)*

**Arch Linux:**
```bash
sudo pacman -S --needed ffmpeg python python-pip git curl github-cli ttf-dejavu
```

### Core Python Packages (`Pillow`, `numpy`)
```bash
python3 -m venv ~/.venvs/vge-core
source ~/.venvs/vge-core/bin/activate
pip install --upgrade pip pillow numpy
# Optional for YAML configs:
pip install pyyaml
```

### Local Whisper ASR (`faster-whisper` recommended)
```bash
python3 -m venv ~/.venvs/vge-asr
source ~/.venvs/vge-asr/bin/activate
pip install --upgrade pip faster-whisper
# Optional alternative:
# pip install openai-whisper
deactivate
```

### Optional: Biotech / Chemistry Visuals (RDKit + Watermark-Free Open-Source PyMOL)
```bash
# Install micromamba: https://mamba.readthedocs.io/en/latest/installation/micromamba-installation.html
"${SHELL}" <(curl -L micro.mamba.pm/install.sh)
micromamba create -y -n pymol-oss -c conda-forge pymol-open-source rdkit pillow numpy
micromamba run -n pymol-oss pymol --version
```

### Optional: DataForSEO Credentials (Linux Secret Service or `.env`)
```bash
# Option A: GNOME Keyring / libsecret
secret-tool store --label="DataForSEO Login" service vge-dataforseo key login
secret-tool store --label="DataForSEO Password" service vge-dataforseo key password

# Option B: Local gitignored .env file
chmod 600 .env
```

### Install the Skill on Linux
```bash
chmod +x install.sh
./install.sh
```

---

## 4. Agent & MCP Connector Setup (All Operating Systems)

1. **GitHub CLI Auth (if creating/updating repos):**
   ```bash
   gh auth login
   ```
2. **WPVibe MCP (WordPress Blog Creation & VideoObject Embed):**
   - Attach the `wpvibe` MCP server to your Antigravity / agent config and connect your company WordPress site (`connect_site` / `list_sites`).
3. **Social Browser Sessions (One-Time Interactive Login):**
   - Sign in once in the Antigravity browser pane on:
     - LinkedIn (Company Page admin + Personal profile + Newsletter)
     - YouTube Studio (Company + Personal channels)
     - X (`x.com`)
     - Instagram (Company + Personal accounts — check **Save login info**)
     - TikTok (`tiktok.com`)
   - Never store raw social passwords in config files or prompts.
4. **Verify Everything:**
   ```bash
   python3 skills/video-growth-engine/scripts/00_check_environment.py \
     --whisper-python ~/.venvs/vge-asr/bin/python
   ```
