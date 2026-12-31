"""A figure that is never animated: a scene that only adds its objects."""

from manim import *

from manim_studio.figure import center_in, style, tint


class ResidualBlock(Scene):
    def construct(self):
        layers = VGroup()
        for text in ("Conv", "Norm", "Conv"):
            frame = Rectangle(
                width=0.55, height=0.3, fill_color=tint(style.colors[0]), fill_opacity=1
            )
            layers += VGroup(frame, center_in(Text(text, font_size=style.small_size), frame))
        plus = VGroup(Circle(radius=0.09), Line(0.05 * LEFT, 0.05 * RIGHT))
        plus.add(plus[1].copy().rotate(PI / 2))
        lead, x = 0.35, MathTex(r"\mathbf{x}")
        used = x.width + 0.05 + 2 * lead + 3 * 0.55 + plus.width
        row = VGroup(*layers, plus).arrange(RIGHT, buff=(style.width - used) / 3)
        row.to_corner(DR, buff=0).shift(lead * LEFT)

        begin = layers.get_left() + lead * LEFT
        fork, height = begin + 0.17 * RIGHT, layers.get_top()[1] + 0.17
        above, below = [plus.get_x(), height, 0], [plus.get_x(), height - 0.02, 0]
        wires = VGroup(
            Arrow(begin, layers[0].get_left()),
            *[Arrow(a.get_right(), b.get_left()) for a, b in zip(row, row[1:])],
            Arrow(plus.get_right(), plus.get_right() + lead * RIGHT),
            VMobject().set_points_as_corners([fork, [fork[0], height, 0], above, below]),
            Arrow(above, plus.get_top()),
        )
        name = Text("identity", font_size=style.small_size, slant=ITALIC)
        name.next_to([row.get_x(), height, 0], UP, buff=0.05)
        self.add(row, wires, Dot(fork), x.next_to(begin, LEFT, buff=0.05), name)
