"""Scaled dot-product attention with small numbers, computed here and not typed in."""

import numpy as np
import look
from manim import *

WORDS = ["The", "cat", "sat", "down"]
D = 4
rng = np.random.default_rng(5)
Q, K = rng.normal(0, 1.4, (2, len(WORDS), D))
SCORES = Q @ K.T / np.sqrt(D)
WEIGHTS = np.exp(SCORES) / np.exp(SCORES).sum(axis=1, keepdims=True)
CELL = 1.12


def chip(word: str, color: str) -> VGroup:
    frame = RoundedRectangle(
        width=1.5, height=0.72, corner_radius=0.14, stroke_color=color, stroke_width=3
    )
    frame.set_fill(interpolate_color(ManimColor("#FFFFFF"), ManimColor(color), 0.12), 1)
    return VGroup(frame, Text(word, font_size=28).move_to(frame))


class Attention(Scene):
    def construct(self):
        cells = VGroup(*[Square(CELL, stroke_color=look.FAINT, stroke_width=2) for _ in range(16)])
        cells.arrange_in_grid(4, 4, buff=0).move_to([0, 0.35, 0])
        rows = [VGroup(*cells[4 * i : 4 * i + 4]) for i in range(4)]
        queries = VGroup(
            *[chip(w, look.BLUE).next_to(r, LEFT, buff=0.35) for w, r in zip(WORDS, rows)]
        )
        keys = VGroup(
            *[
                chip(w, look.ORANGE).scale(0.72).next_to(cells[i], UP, buff=0.22)
                for i, w in enumerate(WORDS)
            ]
        )
        q = Text("queries", font_size=24, color=look.BLUE).next_to(queries, UP, buff=0.3)
        k = Text("keys and values", font_size=24, color=look.ORANGE).next_to(keys, UP, buff=0.2)

        self.next_section("words")
        self.play(
            LaggedStart(*[FadeIn(m, shift=0.2 * RIGHT) for m in queries], lag_ratio=0.15), FadeIn(q)
        )
        self.play(
            LaggedStart(*[FadeIn(m, shift=0.2 * DOWN) for m in keys], lag_ratio=0.15),
            FadeIn(k),
            run_time=0.8,
        )

        def numbers(values, colors):
            return VGroup(
                *[
                    DecimalNumber(v, 2, font_size=30, color=c).move_to(cell)
                    for v, c, cell in zip(values.flat, colors, cells)
                ]
            )

        self.next_section("scores")
        formula = MathTex(
            r"\mathrm{softmax}\Big(", r"\frac{QK^{\top}}{\sqrt{d}}", r"\Big)", r"\,V", font_size=46
        )
        formula.move_to([0, -3.15, 0])
        scores = numbers(SCORES, [look.INK] * 16)
        self.play(FadeIn(cells), FadeIn(formula[1]), run_time=0.6)
        for i, row in enumerate(rows):
            box = SurroundingRectangle(row, color=look.BLUE, stroke_width=4, buff=0)
            self.play(
                FadeIn(box, run_time=0.15),
                LaggedStart(*[FadeIn(n) for n in scores[4 * i : 4 * i + 4]], lag_ratio=0.25),
                run_time=0.55,
            )
            self.remove(box)

        self.next_section("softmax")
        shades = [
            interpolate_color(ManimColor("#FFFFFF"), ManimColor(look.BLUE), float(w) * 0.95)
            for w in WEIGHTS.flat
        ]
        weights = numbers(WEIGHTS, ["#FFFFFF" if w > 0.55 else look.INK for w in WEIGHTS.flat])
        self.play(
            *[c.animate.set_fill(s, 1) for c, s in zip(cells, shades)],
            *[ReplacementTransform(a, b) for a, b in zip(scores, weights)],
            FadeIn(formula[0], formula[2]),
            run_time=1.2,
        )
        total = Text("each row adds up to 1", font_size=24, color=look.SOFT).next_to(
            cells, DOWN, buff=0.22
        )
        self.play(FadeIn(total), run_time=0.4)

        self.next_section("output")
        outputs = VGroup(
            *[chip(w, look.GREEN).next_to(r, RIGHT, buff=0.35) for w, r in zip(WORDS, rows)]
        )
        o = Text("outputs", font_size=24, color=look.GREEN).next_to(outputs, UP, buff=0.3)
        self.play(FadeIn(formula[3], o), run_time=0.4)
        for i, row in enumerate(rows):
            flow = VGroup(
                *[
                    Line(
                        keys[j].get_bottom(),
                        row[j].get_center(),
                        color=look.ORANGE,
                        stroke_width=1 + 13 * WEIGHTS[i, j],
                        stroke_opacity=0.75,
                    )
                    for j in range(4)
                ]
            )
            box = SurroundingRectangle(row, color=look.GREEN, stroke_width=4, buff=0)
            self.play(Create(flow), FadeIn(box), run_time=0.45)
            self.play(FadeOut(flow, box), FadeIn(outputs[i], shift=0.3 * RIGHT), run_time=0.45)
