"""Three click steps on a white background, to sit seamlessly on a default PowerPoint slide."""

from manim import (
    BLACK,
    BLUE_E,
    RED_D,
    Axes,
    Create,
    Dot,
    FadeIn,
    Scene,
    ValueTracker,
    always_redraw,
)


class Derivative(Scene):
    def construct(self):
        axes = Axes(x_range=[-1, 4], y_range=[-1, 5], x_length=8, y_length=6).set_color(BLACK)

        def f(x):
            return 0.3 * x**2 + 0.5

        self.next_section("curve")
        curve = axes.plot(f, x_range=[-1, 3.6], color=BLUE_E, stroke_width=6)
        self.play(Create(axes), Create(curve), run_time=1.5)

        self.next_section("secant")
        h = ValueTracker(2.0)
        secant = always_redraw(
            lambda: axes.plot(
                lambda x: f(1) + (f(1 + h.get_value()) - f(1)) / h.get_value() * (x - 1),
                x_range=[-0.8, 3.6],
                color=RED_D,
                stroke_width=5,
            )
        )
        second = always_redraw(
            lambda: Dot(axes.c2p(1 + h.get_value(), f(1 + h.get_value())), color=RED_D)
        )
        self.play(FadeIn(Dot(axes.c2p(1, f(1)), color=BLACK)), FadeIn(second), Create(secant))

        self.next_section("limit")
        self.play(h.animate.set_value(0.01), run_time=2)
