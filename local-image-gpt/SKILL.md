---
name: local-image-gpt
description: Generate or edit images locally from Codex through an OpenAI-compatible relay/image API using IMAGE_API_KEY and IMAGE_BASE_URL configuration. Use when the user asks for local image generation, relay API image generation, gpt-image-2 generation through a proxy, image editing with reference images or masks, reproducing gpt_image_playground behavior, saving generated images into the current project, or using Images API / Responses API without the built-in image tool.
---

# Local Image GPT

Use this skill to make local API-backed image assets from Codex through an OpenAI-compatible relay. Prefer the bundled CLI instead of rewriting one-off SDK code.

## Requirements

- Prefer `IMAGE_API_KEY` and `IMAGE_BASE_URL`; this skill is intended for relay image APIs, not only official OpenAI keys.
- Use an OpenAI-compatible base URL ending at the API root, for example `https://relay.example.com/v1`.
- Do not ask the user to paste API keys in chat.
- Save final assets under the current project unless the user requests another path.
- When the user asks to configure base URL, API key variable, default model, size, quality, or output folder, create or update `local-image-gpt.json` in the current project from their natural-language request.

## Decision

- Use `scripts/local_image_gpt.py generate` for text-to-image via `/v1/images/generations`.
- Use `scripts/local_image_gpt.py edit` when the user provides input images or a mask; it calls `/v1/images/edits` with multipart form data.
- Use `scripts/local_image_gpt.py responses` when the user explicitly wants Responses API, conversational/image tool behavior, or `image_generation` tool semantics.
- Use `gpt-image-2` by default for Images API.
- Use a main Responses model such as `gpt-5.5` for Responses API; image generation is requested through the `image_generation` tool.

## Workflow

1. Clarify only if prompt, output path, or source image role is ambiguous.
2. Check for config in this order before live generation: command/config file, `IMAGE_BASE_URL` + `IMAGE_API_KEY`, project `.codex/local-image-gpt.json`, global `~/.codex/local-image-gpt.json`, then Codex global `~/.codex/config.toml` and `~/.codex/auth.json`.
3. Choose Images API unless Responses API is specifically useful.
4. Run the CLI from the user's workspace so relative `--out` paths land in the project.
5. Inspect generated files with `view_image` when visual quality matters.
6. Report saved paths, model, endpoint mode, and exact prompt.

## Visual Research

For subjects whose appearance may be unfamiliar, current, or easy to misrepresent, search the web before prompting. This includes public figures, celebrities, fictional characters with established designs, brand products, venues, landmarks, uniforms, historical dress, vehicles, and recent events.

Use reliable visual references and summarize them into concrete prompt details: face shape, hair, clothing, colors, materials, logo placement, proportions, environment, era, and any must-not-change traits. Prefer official sites, reputable image sources, or multiple consistent references. Do not rely on memory for current people, products, or niche subjects when similarity matters.

If the user asks for a living/public person, keep the prompt descriptive and non-deceptive. If exact likeness is important and a source image is available, use edit/reference-image mode rather than pure text generation.

## Local Configuration

Prefer project-local configuration over repeated command flags. The CLI reads the first existing file in this order: `local-image-gpt.json`, `.codex/local-image-gpt.json`, `~/.codex/local-image-gpt.json`. If none exists, it tries Codex global `~/.codex/config.toml` for the active provider `base_url` and `~/.codex/auth.json` for `OPENAI_API_KEY`. The user can also point to another file with `--config` or `LOCAL_IMAGE_GPT_CONFIG`.

Use this shape:

```json
{
  "api_base": "https://relay.example.com/v1",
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
  "responses": {
    "model": "gpt-5.5"
  }
}
```

Config precedence is: command flag, mode-specific config such as `generate.model`, top-level config, environment/default.

Do not store a raw `api_key` in config unless the user explicitly requests it. Prefer `api_key_env`, then ask the user to set that environment variable locally. If no base URL/key can be found, try Codex global config before stopping and telling the user to add `IMAGE_BASE_URL` and `IMAGE_API_KEY` or create one of the config files above.

## CLI Examples

Text-to-image:

```powershell
python C:\Users\abin\.codex\skills\local-image-gpt\scripts\local_image_gpt.py generate `
  --prompt "A clean product photo of a red ceramic mug on a white table" `
  --out output\imagegen\mug.png `
  --size 1024x1024 `
  --quality medium
```

Edit with references:

```powershell
python C:\Users\abin\.codex\skills\local-image-gpt\scripts\local_image_gpt.py edit `
  --prompt "Turn the product into a premium studio hero image. Preserve the object shape." `
  --image input.png `
  --out output\imagegen\edited.png
```

Responses API:

```powershell
python C:\Users\abin\.codex\skills\local-image-gpt\scripts\local_image_gpt.py responses `
  --prompt "Generate a square app icon for a note-taking app, no text." `
  --out output\imagegen\icon.png `
  --model gpt-5.5
```

## Important Behavior

- `--api-base` defaults to `IMAGE_BASE_URL`, config, or Codex global `config.toml` active provider `base_url`. `OPENAI_BASE_URL` is only a compatibility fallback.
- `--config` can point to a JSON config file; without it, the CLI reads `local-image-gpt.json`, `.codex/local-image-gpt.json`, then `~/.codex/local-image-gpt.json`.
- Images API generation sends JSON to `images/generations`.
- Images API edits send multipart form data to `images/edits`, with repeated `image[]` fields and optional `mask`.
- Responses API sends JSON to `responses` with a single `image_generation` tool and `tool_choice: "required"`.
- Add `--b64-json` if the provider supports or requires `response_format=b64_json`.
- Add `--codex-cli-compatible` for compatibility with upstreams that mimic Codex CLI behavior: the CLI adds a prompt rewrite guard, omits `quality`, and splits `--n > 1` into single-image requests.
- `gpt-image-2` does not support native transparent output. For simple transparent assets, generate on a flat chroma key background and remove it locally; for complex alpha, use another workflow only after telling the user.

## References

- Read `references/api-shapes.md` when changing request bodies, debugging a provider, or explaining why a mode behaves differently.
- Use `references/config-example.json` as the template for project-local configuration.
