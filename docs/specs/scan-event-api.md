# Scan Event API Spec

Version: 0.1.0 (draft)
Status: draft

## Purpose

The scan endpoint is the core loop of Animon GO. The player points their
phone camera at an animal, the app crops the viewfinder region, sends it to
the backend, and receives a classification + transformed Animon result.

## Endpoint

**`POST /api/v1/scan`**

### Request

```json
{
  "image_base64": "<base64-encoded JPEG/PNG of cropped animal region>",
  "latitude": 51.5074,
  "longitude": -0.1278,
  "time_of_day": "day"
}
```

### Response (success)

```json
{
  "status": "success",
  "message": "A wild Hydro-Avian emerges from the rain!",
  "animal_family": "avian",
  "animon_species_id": "uuid-here",
  "element": "water",
  "familiarity_tier": "new_encounter",
  "stats": {
    "hp": 65,
    "attack": 70,
    "defense": 50,
    "speed": 95,
    "agility": 85
  }
}
```

### Response (uncertain — low confidence)

```json
{
  "status": "uncertain",
  "message": "No clear signal — try centering and moving closer."
}
```

### Response (error)

```json
{
  "status": "error",
  "message": "Could not process image: image too large (max 5 MB)."
}
```

## Classification mapping (Phase 1 MVP)

The inference service returns a family and confidence score. The game backend
maps this to an Animon species based on family + elemental affinity:

| Animal Family | Element Affinity | Animon Variants (3 each) |
|---------------|------------------|--------------------------|
| Canine        | Fire, Earth, Dark | To be designed |
| Feline        | Dark, Light, Air | To be designed |
| Avian         | Air, Water, Light | To be designed |
| Rodent        | Earth, Air, Dark | To be designed |
| Insect        | Earth, Fire, Water | To be designed |

## Privacy constraints

- Full-frame images are never sent to the server (PRD §5.3).
- The `image_base64` field contains only the cropped region around the animal.
- Images are processed in memory and not persisted (server-side).
- Metadata (latitude/longitude) is stripped before the image reaches any
  storage or logging path.

## Error cases

| Condition | HTTP Status | Response |
|-----------|-------------|----------|
| Missing or malformed base64 | 422 | Validation error (FastAPI default) |
| Image too large (>5 MB) | 413 | `{"status": "error", "message": "..."}` |
| Inference service unavailable | 503 | `{"status": "error", "message": "..."}` |
| No network (client-side) | N/A | Client must handle offline state |

## Future considerations

- **Embedding return:** the endpoint may return a DINOv2 embedding for the
  familiarity heuristic (Feature 2b), gated by a query parameter or feature
  flag. Spec updated when the offline evaluation confirms it improves
  familiarity accuracy.
- **Rate limiting:** Phase 2. MVP assumes a generous per-player rate limit
  enforced server-side.