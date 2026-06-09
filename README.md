# Local Image GPT Skill

`local-image-gpt` is a Codex skill for local image generation and image editing through an OpenAI-compatible relay API. It is designed for proxy/relay image APIs using `IMAGE_BASE_URL` and `IMAGE_API_KEY`, while also supporting fallback to Codex global `config.toml` and `auth.json`.

## What It Provides

- Text-to-image through `POST /v1/images/generations`
- Image editing through `POST /v1/images/edits`
- Responses API image generation through `POST /v1/responses` with the `image_generation` tool
- Project-local and global relay API configuration
- Prompt grounding guidance: Codex should search the web first for unfamiliar people, products, landmarks, historical details, or other visually specific subjects
- Optional command-line testing script

## Package Contents

```text
local-image-gpt-package/
  README.md
  local-image-gpt/
    SKILL.md
    agents/openai.yaml
    scripts/local_image_gpt.py
    references/api-shapes.md
    references/config-example.json
```

Only the `local-image-gpt/` folder is the actual Codex skill. This `README.md` is distribution documentation and does not need to be copied inside the skill.

## Installation

Copy the `local-image-gpt` folder into the user's Codex skills directory.

Windows:

```powershell
Copy-Item -Recurse .\local-image-gpt "$env:USERPROFILE\.codex\skills\local-image-gpt"
```

macOS/Linux:

```bash
mkdir -p ~/.codex/skills
cp -R ./local-image-gpt ~/.codex/skills/local-image-gpt
```

Then restart Codex or open a new Codex session so the skill list refreshes.

## Configuration

This skill is intended for relay APIs. Prefer these environment variables:

```powershell
$env:IMAGE_BASE_URL="https://your-relay.example.com/v1"
$env:IMAGE_API_KEY="your-image-api-key"
```

Persistent Windows user environment variables:

```powershell
[Environment]::SetEnvironmentVariable("IMAGE_BASE_URL", "https://your-relay.example.com/v1", "User")
[Environment]::SetEnvironmentVariable("IMAGE_API_KEY", "your-image-api-key", "User")
```

Alternatively, create a project config file named `local-image-gpt.json`:

```json
{
  "api_base": "https://your-relay.example.com/v1",
  "api_key_env": "IMAGE_API_KEY",
  "size": "1024x1024",
  "quality": "medium",
  "output_format": "png",
  "moderation": "auto",
  "timeout": 600,
  "generate": {
    "model": "gpt-image-2",
    "out": "output/imagegen/generated.png"
  },
  "edit": {
    "model": "gpt-image-2",
    "out": "output/imagegen/edited.png"
  },
  "responses": {
    "model": "gpt-5.5",
    "out": "output/imagegen/responses.png"
  }
}
```

Configuration search order:

1. Explicit CLI flags or `--config`
2. `local-image-gpt.json`
3. `.codex/local-image-gpt.json`
4. `~/.codex/local-image-gpt.json`
5. Environment variables `IMAGE_BASE_URL` and `IMAGE_API_KEY`
6. Compatibility fallback `OPENAI_BASE_URL` and `OPENAI_API_KEY`
7. Codex global `~/.codex/config.toml` active provider `base_url` and `~/.codex/auth.json` `OPENAI_API_KEY`

Do not share config files containing raw API keys. Prefer `api_key_env`.

## Natural-Language Usage In Codex

After installation, users can talk to Codex directly.

Generate:

```text
Use local-image-gpt to generate a clean studio product photo of a red ceramic mug on a white table. Save it to output/imagegen/mug.png.
```

Edit:

```text
Use local-image-gpt to edit output/imagegen/mug.png into a premium studio hero image. Preserve the object shape and save it to output/imagegen/mug-hero.png.
```

Configure by conversation:

```text
Configure local-image-gpt to use IMAGE_BASE_URL as the relay base URL and IMAGE_API_KEY as the API key. Default size 1024x1024, quality medium.
```

Ask Codex to research before generation:

```text
Use local-image-gpt to generate an image of [specific public figure/product/place]. Search the web first for reliable visual references, then generate a prompt with accurate appearance details.
```

## Command-Line Tests

Run from any project folder.

Dry-run configuration resolution without sending an API request:

```powershell
$env:LOCAL_IMAGE_GPT_DRY_RUN="1"
python "$env:USERPROFILE\.codex\skills\local-image-gpt\scripts\local_image_gpt.py" generate --prompt "test"
Remove-Item Env:\LOCAL_IMAGE_GPT_DRY_RUN
```

Generate an image:

```powershell
python "$env:USERPROFILE\.codex\skills\local-image-gpt\scripts\local_image_gpt.py" generate `
  --prompt "A small red ceramic mug on a white table, clean studio product photo, no text" `
  --out output\imagegen\test-generate.png `
  --size 1024x1024 `
  --quality medium
```

Edit an image:

```powershell
python "$env:USERPROFILE\.codex\skills\local-image-gpt\scripts\local_image_gpt.py" edit `
  --prompt "Transform this image into a premium studio product photo, preserve the main object shape, no text" `
  --image output\imagegen\test-generate.png `
  --out output\imagegen\test-edit.png `
  --size 1024x1024 `
  --quality medium
```

Responses API mode:

```powershell
python "$env:USERPROFILE\.codex\skills\local-image-gpt\scripts\local_image_gpt.py" responses `
  --prompt "Generate a square app icon for a minimalist notes app, clean vector-like style, no text" `
  --out output\imagegen\test-responses.png `
  --size 1024x1024 `
  --quality medium
```

## Notes

- The default Images API model is `gpt-image-2`.
- The default Responses API main model is `gpt-5.5`.
- `gpt-image-2` does not support native transparent output. For simple transparent assets, use a flat chroma-key background and remove it locally.
- If exact likeness matters, provide a reference image and use edit/reference mode.
- If a subject's appearance is uncertain, Codex should search the web before generating.
