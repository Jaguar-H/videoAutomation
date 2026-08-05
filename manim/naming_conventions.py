from manim import *

config.pixel_width = 1080
config.pixel_height = 1920
config.frame_height = 8.0
config.frame_width = config.frame_height * config.pixel_width / config.pixel_height

BAD_CODE = """def f(x, y, z):
    a = x + y
    b = a * z
    return b
"""

GOOD_CODE = """def total_price(
    quantity, price, tax
):
    subtotal = quantity * price
    total = subtotal * tax
    return total
"""


class NamingConventions(Scene):
    def construct(self):
        title = Text("Naming Conventions", font_size=40, weight=BOLD)
        title.move_to([-0.2, 2.8, 0])  # near top of safe area
        self.play(Write(title))

        bad_label = Text("Bad", font_size=36, color=RED, weight=BOLD)
        bad_code = Code(
            code_string=BAD_CODE,
            language="python",
            formatter_style="monokai",
            background="window",
        )
        bad_code.scale_to_fit_width(min(bad_code.width, 3.2))
        bad_group = VGroup(bad_label, bad_code).arrange(DOWN, buff=0.4)
        bad_group.scale_to_fit_height(min(bad_group.height, 5.0))
        bad_group.move_to([-0.2, 0.4, 0])  # safe area center

        self.play(FadeIn(bad_group, shift=UP * 0.3))
        self.wait(0.5)

        bad_names = ["f", "x", "y", "z", "a", "b"]
        boxes = VGroup(*[
            SurroundingRectangle(bad_code.code_lines[i], color=RED, buff=0.05)
            for i in [0, 1, 2]
        ])
        self.play(*[Create(b) for b in boxes])
        self.wait(1)
        self.play(FadeOut(boxes))

        self.play(FadeOut(bad_group, shift=UP * 0.3))

        good_label = Text("Good", font_size=36, color=GREEN, weight=BOLD)
        good_code = Code(
            code_string=GOOD_CODE,
            language="python",
            formatter_style="monokai",
            background="window",
        )
        good_code.scale_to_fit_width(min(good_code.width, 3.2))
        good_group = VGroup(good_label, good_code).arrange(DOWN, buff=0.4)
        good_group.scale_to_fit_height(min(good_group.height, 5.0))
        good_group.move_to([-0.2, 0.4, 0])  # safe area center

        self.play(FadeIn(good_group, shift=UP * 0.3))
        self.wait(1.5)

        tip = Text(
            "Names should explain\nwhat the value IS",
            font_size=30,
            color=YELLOW,
            weight=BOLD,
        ).move_to([-0.2, -2.0, 0])  # near bottom of safe area
        self.play(Write(tip))
        self.wait(2)
