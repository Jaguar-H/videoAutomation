from manim import *


class PendulumWave(Scene):
    def construct(self):
        self.camera.background_color = BLACK
        pivot = UP * 2.5
        lengths = np.linspace(1.0, 3.0, 18)
        n = len(lengths)
        colors = [BLUE, BLUE_C, CYAN_A, GREEN_B, YELLOW, ORANGE, RED]

        dots = []
        ropes = []
        for i in range(n):
            d = Circle(
                radius=0.15 / (lengths[i] ** 0.5),
                fill_color=colors[i % len(colors)],
                fill_opacity=1,
            )
            pos = pivot + lengths[i] * DOWN
            d.move_to(pos)
            r = Line(pivot, pos, color=WHITE, stroke_width=2)
            dots.append(d)
            ropes.append(r)

        self.add(pivot, *ropes, *dots)

        for cycle in range(8):
            dt = 0.15 / 30
            base_t = 0.15 * cycle
            for step in range(30):
                t = base_t + (step * dt)
                for i in range(n):
                    omega = np.sqrt(9.8 / lengths[i])
                    theta = (PI / 2.5) * np.cos(omega * t)
                    x = pivot[0] + lengths[i] * np.sin(theta)
                    y = pivot[1] - lengths[i] * np.cos(theta)
                    dots[i].move_to(np.array([x, y]))
                    ropes[i].put_start_and_end_on(pivot, np.array([x, y]))
                self.wait(dt, silent=True)


class WaveInterference(Scene):
    def construct(self):
        self.camera.background_color = BLACK

        src1_pos = [-2, -1.5, 0]
        src2_pos = [2, -1.5, 0]

        src1_dot = Dot(np.array(src1_pos), color=YELLOW)
        src2_dot = Dot(np.array(src2_pos), color=BLUE)

        self.add(src1_dot, src2_dot)

        waves = VGroup()
        max_radius = 5.0
        num_waves = 40
        dt = 0.02

        wait_dur = 8.0
        steps = int(wait_dur / dt)

        for cycle in range(steps):
            t = cycle * dt
            new_waves = VGroup()

            for i in range(num_waves):
                r = (i + t * 2) % max_radius
                opacity = max(0, 1 - r / max_radius) ** 2

                c1 = Circle(radius=r, color=YELLOW, stroke_width=5).move_to(np.array(src1_pos))
                c1.set_stroke(opacity=opacity * 0.8)
                c1.set_fill(opacity=0)

                c2 = Circle(radius=r, color=BLUE, stroke_width=5).move_to(np.array[src2_pos])
                c2.set_stroke(opacity=opacity * 0.8)
                c2.set_fill(opacity=0)

                new_waves.add(c1, c2)

            self.remove(*waves)
            waves.clear()
            waves.add(*new_waves)
            self.wait(dt, silent=True)

        label = Text("Wave Interference", font_size=48).to_edge(DOWN)
        self.play(Write(label), run_time=2)
        self.wait(1)
