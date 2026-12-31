from pathlib import Path

import numpy as np
from manim import *

for kind in (Text, MathTex, DecimalNumber, Integer, Axes, NumberLine):
    kind.set_default(color=BLACK)

RESULTS = Path(__file__).parent.parent / "results"


class Method(Scene):
    def construct(self):
        boxes = VGroup(*[Square(1.6, color=BLUE_E) for _ in range(3)]).arrange(RIGHT, buff=1.2)
        labels = VGroup(*[MathTex(t).move_to(b) for t, b in zip("xhy", boxes)])
        self.next_section("input")
        self.play(Create(boxes[0]), Write(labels[0]), run_time=0.6)
        self.next_section("network")
        arrows = VGroup(
            *[
                Arrow(a.get_right(), b.get_left(), color=BLACK, buff=0.1)
                for a, b in zip(boxes, boxes[1:])
            ]
        )
        self.play(Create(boxes[1:]), Write(labels[1:]), Create(arrows), run_time=0.8)


class Accuracy(Scene):
    def construct(self):
        epoch, baseline, proposed = np.loadtxt(
            RESULTS / "accuracy.csv", delimiter=",", skiprows=1, unpack=True
        )
        axes = Axes(
            x_range=[0, 20, 5],
            y_range=[50, 100, 10],
            x_length=8,
            y_length=5.5,
            axis_config={"include_numbers": True},
        )
        names = axes.get_axis_labels(
            Text("epoch", font_size=28), Text("accuracy (%)", font_size=28)
        )
        self.next_section("baseline")
        first = axes.plot_line_graph(epoch, baseline, line_color=GRAY, add_vertex_dots=False)
        self.play(Create(axes), FadeIn(names), run_time=0.6)
        self.play(Create(first), run_time=0.8)
        self.next_section("proposed")
        second = axes.plot_line_graph(epoch, proposed, line_color=BLUE_E, add_vertex_dots=False)
        self.play(Create(second), run_time=0.8)
