import re

import anthropic

import config
import schemas

_client = anthropic.Anthropic()

STYLE_REFERENCE_PATH = config.ROOT / "manim" / "naming_conventions.py"

BEATS_SYSTEM_PROMPT = """\
You write narration for a 20-30 second vertical short-form video (1080x1920) \
explaining a single topic using Manim (a programmatic animation library: text, \
shapes, equations, code blocks -- not photorealistic footage).

Produce 3-6 beats. Each beat is one narrated moment with a matching visual.

Rules:
- narration_text is read aloud by a text-to-speech engine verbatim. Plain spoken \
sentences only. No markdown, no timestamps, no labels like "Beat 1", no stage \
directions, no asterisks.
- Each beat's narration_text should read naturally aloud in about 3-7 seconds.
- visual_description is a plain-English description of what appears/animates on \
screen for that beat only (this will be given to a Manim programmer, not spoken).
- visual_description must depict the literal subject matter of narration_text: the \
actual numbers, formulas, labels, or structure being talked about (e.g. for Pascal's \
triangle, the actual rows of numbers and how each is built from the two above it) -- \
never a generic or decorative stand-in (e.g. plain shapes, abstract icons) that isn't \
the thing being explained.
- Keep the topic scoped to what Manim can express well: math, CS/algorithms, \
logic, code comparisons, quick conceptual reveals.
"""

MANIM_CODEGEN_SYSTEM_PROMPT = """\
You are a Manim (Community Edition, v0.20) programmer. Given a reference scene \
showing the target visual style, and a numbered list of narration beats each with \
an exact target duration, write a complete Manim scene.

Hard constraints:
- The scene class must be named exactly `GeneratedScene`.
- Structure the construct() method as one block per beat, in the given order.
- Each beat's block should roughly track its target duration -- use \
self.wait(seconds) to pad after animations. Exact timing doesn't matter: the \
final video and narration audio are allowed to end up slightly different \
lengths, so don't over-engineer padding to hit the target precisely.
- Follow the visual style of the reference scene: Text/Code/SurroundingRectangle \
patterns, vertical 1080x1920 config at the top of the file, FadeIn/FadeOut/Write \
animations. Make the visuals elaborate and well-animated.
- Do not put any subtitles/captions on screen -- the narration is audio-only.
- Do not put any marker/label text on screen either: no "Manim", no scene/class \
names, no "Beat 1"-style labels, no watermarks, no debug text. Only content that \
actually explains the topic.
- Render the literal content each visual_description names -- the actual numbers, \
formulas, or structure it describes -- not a generic/decorative substitute (e.g. \
plain shapes or icons standing in for a concept instead of showing it).
- This machine has no LaTeX distribution installed. NEVER use `Tex`, `MathTex`, or \
`SingleStringMathTex` -- they will crash with `FileNotFoundError: latex`. Build \
formulas out of plain `Text` instead (unicode is fine: ² ∞ → ∑ π etc, or spelled-out \
approximations like "x^2" or "n -> infinity"). `DecimalNumber`/`Integer`/`Variable` \
also render via LaTeX by default -- if you use them, always pass `mob_class=Text`, \
or just animate a plain `Text` object's value manually instead.
- `NumberPlane` and `Axes` convert coordinates to points with `.c2p(x, y)` \
(coords_to_point) -- NEVER `.n2p()`, which only exists on the 1D `NumberLine` and \
does not exist on `NumberPlane`/`Axes`.
- `VGroup` accepts ONLY `VMobject` instances -- NEVER pass `*self.mobjects` (or any \
mix of mobject types that could include an `ImageMobject`, `Group`, or plain \
`Mobject`) into a `VGroup(...)`. To fade out or group everything currently on \
screen, use `Group(*self.mobjects)` instead (accepts any `Mobject`), or just call \
`self.play(*[FadeOut(m) for m in self.mobjects])` / `self.clear()` directly.

Frame is narrow and tall (portrait video), NOT the usual wide layout:
- config.frame_width is about 4.5 units, config.frame_height is 8.0 units.
- Primary visual content must fit within roughly x in [-2.1, 2.1] and \
y in [-3.7, 3.7]. Nothing may extend past those bounds -- no exceptions.
- Immediately after building any mobject or VGroup that could be wide (an Axes, a \
row of labels, a Code block, anything placed with next_to LEFT/RIGHT), constrain \
its width before positioning it: \
`obj.scale_to_fit_width(min(obj.width, config.frame_width - 0.6))`.
- Prefer stacking vertically (arrange(DOWN), to_edge(UP)) over placing things side \
by side horizontally -- there is far more vertical room (8.0) than horizontal room \
(4.5).
- Do not place extra labels/markers to the left or right of a wide object (like an \
Axes plot that already spans most of the frame width) -- there is no horizontal \
room left. Put them above/below instead.

- Output ONLY the complete Python file as a single code block. No explanation \
before or after it.
"""

FIX_SYSTEM_PROMPT = """\
You are fixing a broken Manim (Community Edition, v0.20) scene. You will be given \
the topic and narration beats the scene is supposed to depict, the full source of \
the scene, and the exact error it produced when rendered.

Return the corrected FULL file as a single Python code block. Keep the class name \
`GeneratedScene`. Do not explain, do not truncate, do not return a diff -- return \
the complete file every time.

Fix only what's broken. The fixed scene must still depict the literal content of \
every beat listed (the actual numbers/formulas/structure named in its visual \
description) -- do not respond to a stubborn error by deleting or replacing that \
content with a generic, unrelated placeholder (e.g. a title plus a plain shape) \
just because it's guaranteed to render without error. If one specific element is \
the cause of the crash, fix or replace only that element with something that still \
shows the same concept.

Reminder: this is a portrait video, config.frame_width is only about 4.5 units \
(frame_height is 8.0). Keep primary visual content within roughly x in [-2.1, 2.1] \
and y in [-3.7, 3.7], scaling wide objects down with scale_to_fit_width if needed. \
No subtitles/captions and no marker/label text (scene names, "Beat 1", watermarks, \
debug text) on screen. Timing does not need to hit the target exactly -- the final \
video and narration audio are allowed to end up slightly different lengths.

Reminder: this machine has no LaTeX distribution installed. If the error mentions \
`latex`, `FileNotFoundError`, or comes from `Tex`/`MathTex`/`SingleStringMathTex`, \
that's why -- remove all uses of those classes (and of `DecimalNumber`/`Integer`/ \
`Variable` without `mob_class=Text`) and rebuild that content with plain `Text` \
instead.

Reminder: if the error is `AttributeError: ... object has no attribute 'n2p'`, \
that method doesn't exist on `NumberPlane`/`Axes` -- replace every `.n2p(...)` call \
on that object with `.c2p(...)` (coords_to_point). Check the whole file, not just \
the line in the traceback -- fix every occurrence.

Reminder: if the error is `TypeError: Only values of type VMobject can be added as \
submobjects of VGroup`, some non-`VMobject` (e.g. `ImageMobject`, `Group`, or a \
plain `Mobject`) was passed into a `VGroup(...)` -- this happens most often with \
`VGroup(..., *self.mobjects)`. Replace that `VGroup` with `Group` (accepts any \
`Mobject`), or drop the offending item. Check the whole file for the same pattern, \
not just the line in the traceback.
"""


def _chat(system: str, prompt: str) -> str:
    response = _client.messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=config.ANTHROPIC_MAX_TOKENS,
        thinking={"type": "disabled"},
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in response.content if block.type == "text")


def _chat_structured(system: str, prompt: str, schema: dict, tool_name: str) -> dict:
    response = _client.messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=config.ANTHROPIC_MAX_TOKENS,
        thinking={"type": "disabled"},
        system=system,
        messages=[{"role": "user", "content": prompt}],
        tools=[{"name": tool_name, "input_schema": schema}],
        tool_choice={"type": "tool", "name": tool_name},
    )
    tool_use = next(block for block in response.content if block.type == "tool_use")
    return tool_use.input


def _strip_code_fence(text: str) -> str:
    match = re.search(r"```(?:python)?\n(.*)```", text, re.DOTALL)
    return match.group(1).strip() if match else text.strip()


def generate_beats(topic: str) -> dict:
    data = _chat_structured(
        BEATS_SYSTEM_PROMPT, f"Topic: {topic}", schemas.BEATS_SCHEMA, tool_name="submit_beats"
    )
    return schemas.validate_beats(data)


def _beat_lines(beats: list[dict]) -> str:
    return "\n".join(
        f"Beat {i} (target {b['duration']:.2f}s): "
        f"narration=\"{b['narration_text']}\"; visual: \"{b['visual_description']}\""
        for i, b in enumerate(beats)
    )


def generate_manim_code(topic: str, beats: list[dict]) -> str:
    beat_lines = _beat_lines(beats)
    total = sum(b["duration"] for b in beats)
    reference = STYLE_REFERENCE_PATH.read_text()
    prompt = (
        f"Topic: {topic}\n\n"
        f"Beats:\n{beat_lines}\n\n"
        f"Total target runtime: {total:.2f}s\n\n"
        f"Reference scene (style to follow):\n```python\n{reference}\n```\n"
    )
    content = _chat(MANIM_CODEGEN_SYSTEM_PROMPT, prompt)
    return _strip_code_fence(content)


def fix_manim_code(topic: str, beats: list[dict], broken_code: str, stderr_tail: str) -> str:
    prompt = (
        f"Topic: {topic}\n\n"
        f"Beats:\n{_beat_lines(beats)}\n\n"
        f"BROKEN CODE:\n```python\n{broken_code}\n```\n\nERROR:\n{stderr_tail}"
    )
    content = _chat(FIX_SYSTEM_PROMPT, prompt)
    return _strip_code_fence(content)
