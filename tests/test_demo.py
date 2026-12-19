import demo


def test_demo_opens_on_a_loophole():
    page = demo.render({})
    logic, rest = page.split("Model's logic")[1].split("Judge reads the English")
    after = rest.split("After closing loopholes")[1].split("Reference")[0]
    assert "ALLOWED" in logic and "BLOCKED" in after


def test_demo_ignores_bad_choices():
    assert demo.render({"domain": "x", "translation": "999", "cabin": "<script>"}) == demo.render({})
