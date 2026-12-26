from hypothesis import given
from hypothesis import strategies as st

from experiments.sdl.editor import Draft


def test_preedit_cancel_and_commit() -> None:
    draft = Draft()
    draft.preedit = "ни"
    draft.preedit = ""
    assert not draft.text
    draft.preedit = "日本"
    draft.commit("日本")
    assert (draft.text, draft.preedit) == ("日本", "")


def test_composed_text_and_navigation() -> None:
    draft = Draft()
    for chunk in ("Aе", "\u0308", "👩", "\u200d", "💻", "𐐷"):
        draft.commit(chunk)
    draft.move(-1)
    draft.backspace()
    assert draft.text == "Aе\u0308𐐷"
    draft.backspace()
    assert draft.text == "A𐐷"
    draft.paste("раз\r\nдва\n")
    assert draft.text == "Aраз два𐐷"


@given(st.text(max_size=64))
def test_text_events_preserve_unicode(text: str) -> None:
    draft = Draft()
    for char in text:
        draft.commit(char)
    assert draft.text == text
    assert draft.cursor == len(text)
    while draft.cursor:
        old = draft.cursor
        draft.backspace()
        assert draft.cursor < old
    assert not draft.text
