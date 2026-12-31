"""One block of a Transformer encoder, built up in the order in which data flows through it."""

import numpy as np
import look
from manim import *

FLOW = {
    "color": look.INK,
    "stroke_width": 4,
    "buff": 0.06,
    "tip_length": 0.2,
    "max_stroke_width_to_length_ratio": 99,
}


def box(text: str, color: str, width: float) -> VGroup:
    frame = RoundedRectangle(
        width=width, height=2, corner_radius=0.18, stroke_color=color, stroke_width=4
    )
    frame.set_fill(interpolate_color(ManimColor("#FFFFFF"), ManimColor(color), 0.12), 1)
    lines = VGroup(*[Text(line, font_size=42) for line in text.split("\n")]).arrange(
        DOWN, buff=0.16
    )
    return VGroup(frame, lines.move_to(frame))


def plus() -> VGroup:
    ring = Circle(0.3, color=look.INK, stroke_width=4).set_fill("#FFFFFF", 1)
    return VGroup(
        ring,
        Line(0.16 * LEFT, 0.16 * RIGHT, color=look.INK),
        Line(0.16 * DOWN, 0.16 * UP, color=look.INK),
    )


class Encoder(Scene):
    def construct(self):
        embed = box("Token\nembedding", look.ORANGE, 3.7)
        position = plus()
        attention = box("Multi-head\nattention", look.BLUE, 3.7)
        add1 = plus()
        forward = box("Feed-\nforward", look.GREEN, 3.3)
        add2 = plus()
        row = VGroup(embed, position, attention, add1, forward, add2).arrange(RIGHT, buff=0.95)
        row.move_to([-0.55, 0.3, 0])
        end = add2.get_right() + 1.25 * RIGHT

        def arrow(a, b):
            return Arrow(a.get_right(), b.get_left(), **FLOW)

        def shortcut(source, target):
            """The residual connection, over the box."""
            start = source.get_right() + 0.4 * RIGHT
            top = 2.3
            path = VMobject(color=look.SOFT, stroke_width=4).set_points_as_corners(
                [
                    start,
                    [start[0], top, 0],
                    [target.get_x(), top, 0],
                    [target.get_x(), top - 0.05, 0],
                ]
            )
            tip = Arrow([target.get_x(), top, 0], target.get_top(), **{**FLOW, "color": look.SOFT})
            return VGroup(Dot(start, 0.07, color=look.SOFT), path, tip)

        self.next_section("input")
        wave = FunctionGraph(
            lambda x: 0.32 * np.sin(7 * x), x_range=[-0.45, 0.45], color=look.ORANGE, stroke_width=5
        )
        wave.next_to(position, DOWN, buff=1.25)
        signal = Text("position", font_size=34, color=look.SOFT).next_to(wave, DOWN, buff=0.15)
        up = Arrow(wave.get_top(), position.get_bottom(), **FLOW)
        self.play(FadeIn(embed, shift=0.3 * RIGHT))
        self.play(
            GrowArrow(arrow(embed, position)),
            FadeIn(position),
            Create(wave),
            FadeIn(signal),
            GrowArrow(up),
            run_time=1,
        )

        self.next_section("attention")
        self.play(GrowArrow(arrow(position, attention)), FadeIn(attention, shift=0.3 * RIGHT))
        self.play(GrowArrow(arrow(attention, add1)), FadeIn(add1), run_time=0.7)

        self.next_section("residual")
        self.play(Create(shortcut(position, add1)), run_time=1.2)

        self.next_section("feed-forward")
        self.play(GrowArrow(arrow(add1, forward)), FadeIn(forward, shift=0.3 * RIGHT))
        self.play(
            GrowArrow(arrow(forward, add2)),
            FadeIn(add2),
            Create(shortcut(add1, add2)),
            run_time=1.2,
        )
        self.play(GrowArrow(Arrow(add2.get_right(), end, **FLOW)), run_time=0.5)

        self.next_section("repeat")
        block = VGroup(attention, add1, forward, add2)
        left, right = block.get_left()[0] - 0.75, block.get_right()[0] + 0.5
        frame = RoundedRectangle(
            width=right - left,
            height=4.1,
            corner_radius=0.3,
            stroke_color=look.FAINT,
            stroke_width=4,
        )
        frame.move_to([(left + right) / 2, 0.8, 0]).set_z_index(-1)
        times = (
            MathTex(r"\times N", font_size=60, color=look.SOFT)
            .next_to(frame, DOWN, buff=0.2)
            .align_to(frame, RIGHT)
        )
        self.play(Create(frame), FadeIn(times), run_time=1)
