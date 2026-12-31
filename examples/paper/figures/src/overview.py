"""One definition for the paper and for the talk: the paper shows the last state of the scene.

One unit is one inch on paper; font_size and stroke_width are in points. The gaps follow from
the width of the figure, so the same code fits the columns of another venue.
"""

from manim import *

from manim_studio.figure import center_in, style, tint

BLUE_, ORANGE_, GREEN_ = style.colors[:3]


def box(text: str, color: str, width: float = 0.8) -> VGroup:
    frame = RoundedRectangle(
        width=width, height=0.45, stroke_color=color, fill_color=tint(color), fill_opacity=1
    )
    return VGroup(frame, center_in(Text(text), frame))


class Overview(Scene):
    def construct(self):
        image, encoder, pooling = (
            box("Image", style.ink),
            box("Encoder", BLUE_),
            box("Pooling", BLUE_),
        )
        heads = VGroup(box("Box head", ORANGE_, 0.95), box("Class head", GREEN_, 0.95))
        heads.arrange(DOWN, buff=0.25)
        outputs = VGroup(
            MathTex(r"\hat{\mathbf{b}} \in \mathbb{R}^{4}"),
            MathTex(r"\hat{c} \in \{1, \dots, C\}"),
        )
        for head, output in zip(heads, outputs):
            output.next_to(head, RIGHT, buff=0.12)
        right = VGroup(heads, outputs)
        used = sum(m.width for m in (image, encoder, pooling, right))
        row = VGroup(image, encoder, pooling, right).arrange(RIGHT, buff=(style.width - used) / 3)
        right.set_y(0)

        into = Arrow(image.get_right(), encoder.get_left())
        across = Arrow(encoder.get_right(), pooling.get_left())
        shape = MathTex(r"\mathbf{X}", font_size=style.small_size).next_to(into, UP, buff=0.04)
        turn = (pooling.get_right() + heads.get_left()) / 2
        wires = VGroup()
        for head in heads:
            corner = np.array([turn[0], head.get_y(), 0])
            after = corner + 0.02 * RIGHT  # past the corner, which is then drawn as one line
            path = VMobject().set_points_as_corners(
                [pooling.get_right(), [turn[0], 0, 0], corner, after]
            )
            wires += VGroup(path, Arrow(corner, head.get_left()))

        self.next_section("image")
        self.play(FadeIn(image))
        self.next_section("encoder")
        self.play(GrowArrow(into), FadeIn(shape))
        self.play(FadeIn(encoder), run_time=0.6)
        self.play(GrowArrow(across), FadeIn(pooling))
        for name, head, wire, output in zip(["box", "class"], heads, wires, outputs):
            self.next_section(name)
            self.play(Create(wire), run_time=0.6)
            self.play(FadeIn(head), Write(output))
