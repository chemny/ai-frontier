# AI Frontier

English | [中文](README.zh.md)

## Overview

Turn AI launches, CEO interviews, and product demos into clear, neutral Chinese commentary. Deliver narration, evidence tables, shot plans, and subtitles, with optional video production through existing local services.

## Preview

Source material → evidence and narration → voice review → avatar sample → interview footage and explanatory graphics → layered workbench → review and export.

Interview media, voice samples, and presenter screenshots are omitted to keep private project assets out of the reusable skill.

## Features

| Capability | What it helps you do |
|---|---|
| Chinese commentary | Separate source statements, interviewer views, and editorial explanation |
| Production handoff | Prepare narration, evidence, shot plans, and subtitle rules |
| Optional local production | Connect a TTS CLI and ComfyUI, with voice and short-clip review first |
| Layered workbench | Edit video, audio, captions, graphics, and labels separately |
| Quality checks | Inspect dependencies, layout, change impacts, and export versions |

## Installation

### Requirements

Prepare only the tools needed for the selected stage.

| Item | Requirement |
|---|---|
| Content preparation | An Agent supporting local Skills; Python 3.9+ for validators |
| Link acquisition | Separately supplied cmm-content-downloader; skip when a transcript is available |
| Video production | Node.js, FFmpeg, HyperFrames CLI, browser, TTS and avatar services as needed; Playwright for legacy workbench compatibility |

### Quick Installation

Ask your Agent: “Install https://github.com/chemny/ai-frontier as the ai-frontier Skill in your skill directory. Check the required environment first and report missing dependencies without installing other tools.”

Start a fresh session, ask the Agent to read SKILL.md and check the content-stage environment. See the [migration guide](references/environment.md) for macOS/Windows paths, UTF-8 settings, and service configuration.

## Local project dashboard

Run `python3 assets/project-studio/server.py` from the repository root and open [Projects](http://127.0.0.1:8812/studio). Use `--port 8813` if needed. Paste a link to suggest a title or select a local video. Online import needs Node.js, CMM Content Downloader in `~/.agents/skills/cmm-content-downloader`, and yt-dlp. Install FFmpeg and ffprobe for video processing. Transcription without captions requires whisper-cli and a local model selected via `VIDEO_DOWNLOAD_TRANSCRIBE_MODEL`.

Project media defaults to `~/.local/share/ai-frontier/studio` (override with `--data`). Text drafts and navigation persist in the current browser. Portrait and voice selections are session previews. The seven-step UI handles import and transcription. Production and editing continue through the Agent and HyperFrames.

## Quick Start

“Use AI Frontier to analyze this timestamped interview transcript. Deliver the key arguments, evidence table, and a complete Chinese narration script. Do not generate video.”

## Usage Examples

- “Create an avatar/interview/graphic shot plan and subtitle segmentation from the approved narration.”
- “Inspect the existing workbench layout and unexported changes without generating or exporting video.”
- With local services configured: “Create a short voice preview first; wait for approval before generating an avatar sample.”

## How It Works

The Agent reviews sources and writes original commentary. Python scripts validate data and environments and adapt TTS/ComfyUI tasks. New projects use HyperFrames Studio for layered preview and editing, running as a native background service. HyperFrames and FFmpeg handle authorized 24 fps export. The old Canvas workbench remains available only for existing-project compatibility.

The TTS CLI, models, and presenter assets are not bundled and must be supplied through project configuration. The avatar adapter uses native ComfyUI workflows without another avatar Skill. Automated checks do not replace listening and visual review.

## Repository Structure

- `SKILL.md`: Agent entry point.
- `references/`: Writing, audio, avatar, workbench, and migration rules.
- `assets/`: Configuration examples, [edit-plan template](assets/edit-plan.example.json), data templates, six explanatory-graphic templates, and workbench.
- `scripts/`: Environment checks, validators, and production adapters.
- `tests/`: Validator and workbench tests.
- `agents/`: Agent display configuration.

## License

No open-source license is included. Third-party tools, models, and media are not distributed here; their licenses are handled separately.

## About Me

Maintained by the repository owner for AI industry content production.
