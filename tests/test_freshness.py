import pytest

from manim_studio.freshness import scene_digest

FILE = """
import math
from manim import *
SIZE = 2

def used(): return deeper()
def deeper(): return SIZE
def unused(): return 1

class Base(Scene):
    pass

class A(Base):
    def construct(self):
        self.play(Create(Square(used())))

class B(Base):
    def construct(self):
        self.wait()
"""


def changes(old, new, scene="A", file=FILE):
    assert old in file
    return scene_digest(file.encode(), scene) != scene_digest(
        file.replace(old, new).encode(), scene
    )


@pytest.mark.parametrize(
    "old, new",
    [
        ("Create", "FadeIn"),  # the scene
        ("SIZE = 2", "SIZE = 3"),  # module level
        ("return SIZE", "return SIZE + 1"),  # a function used by a function
        ("class Base(Scene):\n    pass", "class Base(Scene):\n    x = 1"),  # the base class
        ("import math", "import cmath"),
    ],
)
def test_changes_that_matter(old, new):
    assert changes(old, new)


@pytest.mark.parametrize(
    "old, new",
    [
        ("self.wait()", "self.wait(2)"),  # another scene
        ("return 1", "return 2"),  # an unused function
        ("SIZE = 2", "SIZE = 2  # cm\n\n"),  # comments and layout
    ],
)
def test_changes_that_do_not_matter(old, new):
    assert not changes(old, new)


def test_when_in_doubt_everything_matters():
    dynamic = FILE.replace("used()))", "globals()['un' + 'used']()))")
    assert changes("return 1", "return 2", file=dynamic)
    assert changes("return 1", "return 2", file=FILE.replace("used()))", "getattr(X, 'unused')))"))
    assert changes("return 1", "return 2", file=FILE.replace("def unused", "@register\ndef unused"))
    assert changes("return 1", "return 2", file=FILE + "\nunused()\n")
    assert changes("return 1", "return 2", file=FILE + "\n1 +\n")  # syntax error
    assert changes("return 1", "return 2", scene="Missing")


def test_a_later_definition_of_the_same_name_counts():
    assert changes("return 9", "return 8", file=FILE + "\ndef used(): return 9\n")
