# API Shapes

This reference distills the relevant behavior from `CookSleep/gpt_image_playground`.

## Defaults

- Images API model: `gpt-image-2`
- Responses API model: `gpt-5.5`
- Base URL: relay `IMAGE_BASE_URL`, config `api_base`, or active provider `base_url` in `~/.codex/config.toml`
- Params: `size`, `quality`, `output_format`, `output_compression`, `moderation`, `n`
- Config search path: `local-image-gpt.json`, `.codex/local-image-gpt.json`, `~/.codex/local-image-gpt.json`, then Codex global `~/.codex/config.toml` and `~/.codex/auth.json`

## Prompt Grounding

Search the web before generating visually specific subjects when memory may be stale or incomplete. Convert references into promptable features rather than vague names:

- Public figures: hairstyle, face shape, clothing, age-era, pose, and non-deceptive context
- Products: exact colorways, proportions, materials, labels, ports/buttons, packaging details
- Places: architectural style, signature skyline/landmarks, lighting, season
- Historical or uniformed subjects: time period, garment silhouette, colors, insignia, materials
- Fictional/IP-like designs: established silhouette, palette, costume pieces, accessories

Use edit/reference mode when a user provides a source image and similarity matters.

## Images API Generate

Endpoint: `POST /v1/images/generations`

Headers:

```http
Authorization: Bearer $OPENAI_API_KEY
Content-Type: application/json
```

Body:

```json
{
  "model": "gpt-image-2",
  "prompt": "...",
  "size": "auto",
  "output_format": "png",
  "moderation": "auto",
  "quality": "auto"
}
```

Optional fields:

- `n` only when greater than 1
- `output_compression` only for non-PNG formats
- `response_format: "b64_json"` for compatible providers
- `stream: true`, `partial_images: 1..3` for SSE streaming providers

## Images API Edit

Endpoint: `POST /v1/images/edits`

Form fields:

- `model`
- `prompt`
- `size`
- `output_format`
- `moderation`
- `quality` unless Codex CLI compatibility is enabled
- repeated `image[]`
- optional `mask`
- optional `n`, `response_format`, `stream`, `partial_images`

## Responses API

Endpoint: `POST /v1/responses`

Use the main model in `model`, not `gpt-image-2`. Request image output by adding an `image_generation` tool.

```json
{
  "model": "gpt-5.5",
  "input": "Use the following text as the complete prompt. Do not rewrite it:\n...",
  "tools": [
    {
      "type": "image_generation",
      "action": "generate",
      "size": "auto",
      "output_format": "png",
      "moderation": "auto",
      "quality": "auto"
    }
  ],
  "tool_choice": "required"
}
```

For edits, set tool `action` to `edit`, provide input images in `input` content as `input_image`, and optionally pass:

```json
{
  "input_image_mask": { "image_url": "data:image/png;base64,..." }
}
```

## Parsing Results

Images API:

- Prefer `data[].b64_json`
- If `data[].url` is returned, download the URL and save bytes locally

Responses API:

- Find output items with `type: "image_generation_call"`
- Result may be a base64 string or an object with `b64_json`, `base64`, `image`, or `data`
- Preserve `revised_prompt` if present for diagnostics
