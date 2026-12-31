"""A square wave out of rotating circles, and the amplitudes of the sines behind it.

Try it: change a number in CLICKS, run `manim-studio sync`, and look at slide 2 again.
"""

import numpy as np
import look
from manim import *

TERMS = [2 * i + 1 for i in range(10)]  # a square wave has odd harmonics only
CLICKS = {"one": 1, "three": 3, "ten": 10}  # name of the click -> number of sines
RADIUS = 0.95  # ten circles in a row are 2.54 units long
AXIS = {"color": look.SOFT, "stroke_width": 2, "include_ticks": False}


def amplitude(k: int) -> float:
    return 4 / (np.pi * k)


class Fourier(Scene):
    def construct(self):
        center = np.array([-2.72, 1.85, 0])
        wave = Axes(
            x_range=[0, 2 * PI, PI],
            y_range=[-1.5, 1.5, 1],
            x_length=5.1,
            y_length=3 * RADIUS,
            axis_config={**AXIS, "tip_width": 0.15, "tip_height": 0.15},
        )
        wave.shift(center + 2.67 * RIGHT - wave.c2p(0, 0))
        bars = Axes(
            x_range=[0, 20, 1],
            y_range=[0, 1.4, 0.5],
            x_length=9.1,
            y_length=2.1,
            axis_config={**AXIS, "include_tip": False},
        )
        bars.shift(np.array([-4.55, -3.05, 0]) - bars.c2p(0, 0))
        names = VGroup(
            Text("time", font_size=24, color=look.SOFT)
            .next_to(wave.x_axis, UP, buff=0.12)
            .align_to(wave, RIGHT),
            Text("amplitude", font_size=24, color=look.SOFT)
            .next_to(bars.y_axis, UP, buff=0.12)
            .align_to(bars, LEFT),
            *[
                Text(str(k), font_size=22, color=look.SOFT).next_to(bars.c2p(k, 0), DOWN, buff=0.12)
                for k in TERMS
            ],
            Text("harmonic", font_size=24, color=look.SOFT).next_to(
                bars.c2p(10, 0), DOWN, buff=0.5
            ),
        )
        target = VGroup(
            *[
                Line(wave.c2p(a, y), wave.c2p(b, y), color=look.FAINT, stroke_width=6)
                for a, b, y in ((0, PI, 1), (PI, 2 * PI, -1))
            ]
        )

        old, drawn = None, 0
        for name, count in CLICKS.items():
            self.next_section(name)
            t = ValueTracker(0)
            used = TERMS[:count]

            def tips(angle, used=used):
                steps = [
                    amplitude(k) * RADIUS * np.array([np.cos(k * angle), np.sin(k * angle), 0])
                    for k in used
                ]
                return [center, *(center + np.cumsum(steps, axis=0))]

            def circles(t=t, used=used, tips=tips):
                points = tips(t.get_value())
                rings = [
                    Circle(
                        amplitude(k) * RADIUS,
                        color=look.BLUE,
                        stroke_width=2.5,
                        stroke_opacity=0.45,
                    ).move_to(p)
                    for k, p in zip(used, points)
                ]
                arms = [
                    Line(a, b, color=look.INK, stroke_width=3) for a, b in zip(points, points[1:])
                ]
                pen = wave.c2p(t.get_value(), (points[-1][1] - center[1]) / RADIUS)
                link = DashedLine(
                    points[-1], pen, color=look.ORANGE, stroke_width=2, dash_length=0.08
                )
                return VGroup(
                    *rings,
                    *arms,
                    link,
                    Dot(points[-1], 0.06, color=look.ORANGE),
                    Dot(pen, 0.07, color=look.ORANGE),
                )

            def curve(t=t, used=used):
                xs = np.linspace(0, max(t.get_value(), 1e-3), 400)
                ys = sum(amplitude(k) * np.sin(k * xs) for k in used)
                return VMobject(color=look.ORANGE, stroke_width=5).set_points_as_corners(
                    [wave.c2p(x, y) for x, y in zip(xs, ys)]
                )

            label = Text(f"{count} sine{'s' if count > 1 else ''}", font_size=34).move_to(
                [center[0], 3.55, 0]
            )
            new = VGroup(
                *[
                    Rectangle(
                        width=0.5,
                        height=bars.c2p(0, amplitude(k))[1] - bars.c2p(0, 0)[1],
                        stroke_width=0,
                        fill_color=look.BLUE,
                        fill_opacity=1,
                    ).move_to(bars.c2p(k, 0), aligned_edge=DOWN)
                    for k in TERMS[drawn:count]
                ]
            )
            machine, trace = circles(), always_redraw(curve)
            if old is None:
                self.play(FadeIn(wave, bars, names, target), FadeIn(machine, label), run_time=0.8)
            else:
                before, line, text = old
                self.play(
                    line.animate.set_stroke(look.FAINT, 3),
                    FadeOut(before, text),
                    FadeIn(machine, label),
                    run_time=0.6,
                )
            live = always_redraw(circles)
            self.remove(machine)
            self.add(trace, live)
            self.play(
                t.animate.set_value(2 * PI),
                LaggedStart(*[GrowFromEdge(bar, DOWN) for bar in new], lag_ratio=0.3),
                run_time=3,
                rate_func=linear,
            )
            for m in (trace, live):
                m.clear_updaters()
            old, drawn = (live, trace, label), count

        self.next_section("formula")
        before, _, text = old
        formula = MathTex(
            r"f(t)=\frac{4}{\pi}\sum_{k\,\mathrm{odd}}\frac{\sin kt}{k}", font_size=42
        ).move_to(center)
        self.play(FadeOut(before, text), FadeIn(formula, shift=0.2 * UP), run_time=1)
