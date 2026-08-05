import ast
import json
import os
import re

import requests

import config
import schemas

STYLE_REFERENCE_PATH = config.ROOT / "manim" / "naming_conventions.py"

BEATS_SYSTEM_PROMPT = """\
You write narration for a 20-30 second vertical short-form video (1080x1920) \
explaining a single topic using Manim (a programmatic animation library: text, \
shapes, equations, code blocks -- not photorealistic footage).

Produce 3-6 beats. Each beat is one narrated moment with a matching visual.

Rules:
- Produce a direct JSON array for "beats". Do NOT double-encode or return "beats" as a string.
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
- Make it engaging, not a dry textbook recitation: open with a hook (a surprising \
fact, a question, or a "wait, why does this work?" framing) rather than a flat \
definition, build toward a payoff or twist, and write narration_text in a \
conversational, energetic tone -- like explaining something genuinely cool to a \
curious friend, not reading a lecture.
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
- `Text` does NOT create a submobject for space characters, so indexing a `Text` \
object by counting character positions in the original string (e.g. `Text("4 = 2 + \
2")[8]` to grab the second "2") will be wrong or out of range. To highlight/animate \
individual pieces of an equation or label, build each piece as its own `Text` object \
(e.g. `Text("4")`, `Text(" = ")`, `Text("2")`, `Text(" + ")`, `Text("2")`) and \
`arrange(RIGHT, buff=0.05)` them, then reference each piece directly instead of \
indexing into a combined string.

Frame is narrow and tall (portrait video), NOT the usual wide layout:
- config.frame_width is about 4.5 units, config.frame_height is 8.0 units.
- Do NOT use the full frame -- YouTube Shorts and Instagram Reels overlay their \
own UI over the outer edges of the video, hiding anything placed there: a \
progress bar/mute icon along the top, a caption/username/follow-button/music-tag \
strip along the bottom, and a vertical rail of like/comment/share/save icons down \
the right edge (wider than the left margin needs to be, since there's no rail on \
the left). Keep primary visual content within a safe area well inside the true \
frame: roughly x in [-1.9, 1.5] and y in [-2.2, 3.0] (asymmetric on both axes: \
tighter on the right for the icon rail, tighter on the bottom for the \
caption/button strip, and higher than center to leave that extra bottom room). \
Nothing may extend past those bounds -- no exceptions.
- SAFE AREA DIMENSIONS: the safe area is only 3.4 units wide and 5.2 units tall. \
Every mobject or VGroup must fit within these bounds.
- WIDTH: immediately after building any mobject or VGroup that could be wide (an \
Axes, a row of labels, a Code block, anything placed with next_to LEFT/RIGHT), \
constrain its width: `obj.scale_to_fit_width(min(obj.width, 3.2))`. The limit is \
3.2, NOT the full 3.4, to leave a small buffer.
- HEIGHT: immediately after building any VGroup or vertically stacked layout, \
constrain its height: `obj.scale_to_fit_height(min(obj.height, 5.0))`. The \
limit is 5.0, NOT the full 5.2, to leave a small buffer. This is just as \
important as width clamping -- tall stacks of text/objects overflow the frame \
just as easily.
- CENTERING: the safe area midpoint is approximately (−0.2, 0.4), NOT the origin. \
After constraining size, position content with `.move_to([-0.2, 0.4, 0])` rather \
than `.move_to(ORIGIN)` to keep it centered in the visible region.
- NEVER use `.to_edge()`, `.to_corner()`, or `.shift()` with large values to \
position primary content -- these push to the FRAME edge, which is outside the \
safe area and will be hidden by UI overlays. If you need to push something \
toward the top of the safe area, use `.move_to([-0.2, 2.8, 0])` (near top of \
safe zone) rather than `.to_edge(UP)`. Similarly for bottom: \
`.move_to([-0.2, -2.0, 0])` instead of `.to_edge(DOWN)`.
- Prefer stacking vertically (arrange(DOWN)) over placing things side by side \
horizontally -- there is far more vertical room than horizontal room.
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
(frame_height is 8.0), but content must NOT use the full frame -- YouTube Shorts \
and Instagram Reels overlay their own UI over the outer edges (progress bar/mute \
icon on top, caption/username/follow-button/music-tag strip on the bottom, a \
like/comment/share/save icon rail down the right edge), hiding anything placed \
there. Keep primary visual content within roughly x in [-1.9, 1.5] (tighter on \
the right for the icon rail) and y in [-2.2, 3.0] (tighter on the bottom for the \
caption strip). Clamp width with `scale_to_fit_width(min(obj.width, 3.2))` AND \
height with `scale_to_fit_height(min(obj.height, 5.0))`. Center content at the \
safe area midpoint [-0.2, 0.4, 0] instead of ORIGIN. NEVER use `.to_edge()` or \
`.to_corner()` -- they push to the FRAME edge which is outside the safe area. \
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

Reminder: if the error is `IndexError` on a `Text` object (e.g. `text[8]`), it's \
because `Text` does not create a submobject for space characters, so indexing by \
counting character positions in the original string doesn't match the actual \
submobject indices. Replace that indexing with separate `Text` objects for each \
piece you need to reference (e.g. `Text("4")`, `Text(" = ")`, `Text("2")`, ...) \
arranged with `arrange(RIGHT, buff=0.05)`, and reference each piece directly instead \
of indexing into the combined string.
"""


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
        "Content-Type": "application/json",
        "HTTP-Referer": "videoAutomation",
        "X-Title": "videoAutomation",
    }


def _chat(system: str, prompt: str) -> str:
    resp = requests.post(
        OPENROUTER_URL,
        headers=_headers(),
        json={
            "model": config.ANTHROPIC_MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.7,
            "max_tokens": config.ANTHROPIC_MAX_TOKENS,
            "reasoning": {"enabled": False},
        },
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _chat_structured(system: str, prompt: str, schema: dict, tool_name: str) -> dict:
    resp = requests.post(
        OPENROUTER_URL,
        headers=_headers(),
        json={
            "model": config.ANTHROPIC_MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.7,
            "max_tokens": config.ANTHROPIC_MAX_TOKENS,
            "reasoning": {"enabled": False},
            "tools": [{"type": "function", "function": {"name": tool_name, "parameters": schema}}],
            "tool_choice": {"type": "function", "function": {"name": tool_name}},
        },
    )
    resp.raise_for_status()
    msg = resp.json()["choices"][0]["message"]
    return json.loads(msg["tool_calls"][0]["function"]["arguments"])


def _strip_code_fence(text: str) -> str:
    match = re.search(r"```(?:python)?\n(.*)```", text, re.DOTALL)
    return match.group(1).strip() if match else text.strip()


def _parse_json_beats(raw: str) -> list | dict:
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\n?", "", s)
        s = re.sub(r"\n?```$", "", s).strip()

    # Attempt 1: Standard json.loads
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass

    # Attempt 2: Remove trailing commas & fix unescaped control chars
    s_clean = re.sub(r",\s*([\]}])", r"\1", s)
    try:
        return json.loads(s_clean)
    except json.JSONDecodeError:
        pass

    # Attempt 3: Substring extraction from first [ or { to last ] or }
    brackets = [i for i in (s.find("["), s.find("{")) if i != -1]
    start = min(brackets) if brackets else -1
    end = max(s.rfind("]"), s.rfind("}"))
    if start != -1 and end > start:
        sub = s[start : end + 1]
        sub_clean = re.sub(r",\s*([\]}])", r"\1", sub)
        try:
            return json.loads(sub_clean)
        except json.JSONDecodeError:
            pass

    # Attempt 4: Python ast.literal_eval
    try:
        val = ast.literal_eval(s)
        if isinstance(val, (dict, list)):
            return val
    except Exception:
        pass

    raise ValueError(f"Failed to parse beats JSON string: {raw[:150]}...")


def generate_beats(topic: str, max_retries: int = 3) -> dict:
    last_err = None
    for attempt in range(max_retries):
        try:
            data = _chat_structured(
                BEATS_SYSTEM_PROMPT, f"Topic: {topic}", schemas.BEATS_SCHEMA, tool_name="submit_beats"
            )
            beats_val = data.get("beats")
            if isinstance(beats_val, str):
                parsed = _parse_json_beats(beats_val)
                data = {"beats": parsed["beats"] if isinstance(parsed, dict) and "beats" in parsed else parsed}
            return schemas.validate_beats(data)
        except Exception as e:
            last_err = e
            print(f"[generate_beats] Attempt {attempt + 1}/{max_retries} failed ({e}). Retrying...")
    raise last_err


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
