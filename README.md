# AI Skills

My personal bank of skills for AI agents. Each skill is a self-contained folder with a runbook (`SKILL.md`), reference documents, scripts and templates. They work in **Claude Code**, **Antigravity**, **Codex** and other agents that read the `SKILL.md` format.

## Skills

### Video and content

| Skill | Start from | Get |
| --- | --- | --- |
| [**video-growth-engine**](./skills/video-growth-engine/SKILL.md) | One raw video: a talk, walkthrough or interview | A clean, enriched YouTube video, a blog post, and Shorts scheduled daily on all channels |
| [**testimonial-video-engine**](./skills/testimonial-video-engine/SKILL.md) | A client interview, an engineer interview and project assets | A 4-8 minute customer story in 4K with intro, visuals, quotes and subtitles, plus thumbnails, Shorts and a blog post |

**Which one?** One recording: `video-growth-engine`. A customer story cut from several people: `testimonial-video-engine`. The testimonial skill uses the first one to render and schedule Shorts, so install both.

## Install

Clone the repository:

```bash
gh repo clone ogurbych/ai-skills && cd ai-skills
```

| | macOS / Linux | Windows (PowerShell) |
| --- | --- | --- |
| All skills | `./install.sh` | `.\install.ps1` |
| One skill | `./install.sh testimonial-video-engine` | `.\install.ps1 testimonial-video-engine` |
| Into one project | `./install.sh --workspace /path/to/project` | `.\install.ps1 -Workspace C:\path\to\project` |

The installer covers Claude Code (`~/.claude/skills`), Antigravity (`~/.gemini/config/skills`) and other agents (`~/.agents/skills`). On macOS and Linux it creates links, so `git pull` updates every agent at once. On Windows, or with `--copy`, run it again after an update.

> **Upgrading from an earlier version?** The `skill/` folder is now `skills/`. Run the installer again to repair old links.

Both video skills need Python 3.10+, FFmpeg and a local Whisper. Each has a checker:

```bash
python3 skills/video-growth-engine/scripts/00_check_environment.py
python3 skills/testimonial-video-engine/scripts/00_check_environment.py
```

Full setup for macOS, Windows and Linux: [installation-guide.md](./skills/video-growth-engine/references/installation-guide.md). The testimonial skill can also use `pip install pyrnnoise` for noisy recordings.

## Use

Ask for the result and name the skill:

```text
Use the video-growth-engine skill on raw_video.mp4 with my config.json.
Start with Stage 1 and stop for my approval before publishing anything.
```

```text
Use the testimonial-video-engine skill on this folder. The client interview is in raw/.
Transcribe it, show me the plot, then write 4-6 questions for our architect.
```

### How the testimonial pipeline works

```mermaid
flowchart LR
    A[Client interview] --> B[Plot]
    B --> C[Architect script]
    C --> D[Architect interview]
    B --> E[Anonymized visuals]
    D --> F[Edit plan]
    E --> F
    G[Intro + rundown] --> H
    F --> H[Preview]
    H --> I{QA + review}
    I -- 5-20 rounds --> F
    I -- approved --> J[4K master + SRT]
    J --> K[Thumbnails, metadata]
    J --> L[Shorts]
    J --> M[Blog post]
```

## Repository layout

```text
ai-skills/
├── install.sh, install.ps1
└── skills/
    └── <skill-name>/
        ├── SKILL.md       # what the agent reads first: when to use it, stages, approval gates
        ├── references/    # details, read only when a stage needs them
        ├── scripts/       # the deterministic work
        └── templates/     # example configs to copy into a project
```

## Add a skill

1. Create `skills/<skill-name>/SKILL.md` with `name` (same as the folder) and `description` in the front matter. The description decides when an agent picks the skill, so say what it does, when to use it, and when to use another one.
2. Keep `SKILL.md` short and move details to `references/`.
3. Add a row to the table above. The installer finds new skills by itself.

## Ground rules

- **No secrets and no client data.** Passwords, API keys, client names, internal links and lead lists stay in local files. `config.json`, `project.json`, `edit_plan.json` and media are gitignored.
- **A person approves** everything that goes public: videos, posts, website changes, schedules.
- **Agents do not bypass** logins, 2FA or CAPTCHAs.

## License

[MIT](./LICENSE)
