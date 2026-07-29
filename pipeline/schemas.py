BEATS_SCHEMA = {
    "type": "object",
    "properties": {
        "beats": {
            "type": "array",
            "minItems": 3,
            "maxItems": 8,
            "items": {
                "type": "object",
                "properties": {
                    "narration_text": {"type": "string"},
                    "visual_description": {"type": "string"},
                },
                "required": ["narration_text", "visual_description"],
            },
        },
    },
    "required": ["beats"],
}


def validate_beats(data: dict) -> dict:
    beats = data["beats"]
    assert isinstance(beats, list), f"expected beats to be a list, got {type(beats).__name__}"
    assert 1 <= len(beats) <= 8, f"expected a handful of beats, got {len(beats)}"
    assert all(
        b["narration_text"].strip() and b["visual_description"].strip() for b in beats
    ), "got an empty narration_text or visual_description"
    return data
