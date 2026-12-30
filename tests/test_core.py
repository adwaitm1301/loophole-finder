import pytest

from loophole_finder.checker import allowed_cases, gold_cases, score
from loophole_finder.domains import CANCEL, DOMAINS
from loophole_finder.guard import Guard
from loophole_finder.parser import BadFormula, parse
from loophole_finder.repair import complete, repair

LOOSE = [
    "Implies(hours_since_booking <= 24, allowed)",
    "Implies(airline_cancelled, allowed)",
    "Implies(cabin == 'business', allowed)",
    "Implies(And(has_insurance, Or(reason == 'health', reason == 'weather')), allowed)",
    "Implies(any_segment_flown, Not(allowed))",
]


def mistakes(rules, domain):
    return score(allowed_cases(rules, domain), gold_cases(domain))


def test_loose_rules_have_loopholes_and_completion_closes_them():
    rules = [parse(text, CANCEL) for text in LOOSE]
    assert mistakes(rules, CANCEL)["loopholes"] > 0
    assert mistakes(complete(rules, CANCEL), CANCEL) == {"loopholes": 0, "wrong_blocks": 0}


@pytest.mark.parametrize("domain", DOMAINS.values(), ids=list(DOMAINS))
def test_repair_with_a_perfect_judge_is_exact(domain):
    truth = dict(zip(map(str, domain.cases()), gold_cases(domain)))
    fixed, _ = repair([], domain, lambda case: truth[str(case)])
    assert mistakes(fixed, domain) == {"loopholes": 0, "wrong_blocks": 0}


@pytest.mark.parametrize("text", [
    "__import__('os').system('dir')",
    "allowed.__class__",
    "Implies(unknown_thing, allowed)",
    "cabin == 'first_class'",
    "hours_since_booking",
    "cabin < 3",
])
def test_parser_rejects_bad_input(text):
    with pytest.raises(BadFormula):
        parse(text, CANCEL)


def test_slips_are_fixed_without_changing_meaning():
    written = parse("allowed = cabin == 'business' Or airline_cancelled", CANCEL)
    meant = parse("allowed == Or(cabin == 'business', airline_cancelled)", CANCEL)
    assert written.eq(meant)


@pytest.mark.parametrize("written, meant", [
    ("Implies(and(has_insurance == True, reason == 'health'), allowed)",
     "Implies(And(has_insurance, reason == 'health'), allowed)"),
    ("not airline_cancelled or any_segment_flown Implies allowed",
     "Implies(Or(Not(airline_cancelled), any_segment_flown), allowed)"),
    ("allowed <==> (airline_cancelled AND NOT any_segment_flown)",
     "allowed == And(airline_cancelled, Not(any_segment_flown))"),
    ("¬any_segment_flown ∧ airline_cancelled → allowed",
     "Implies(And(Not(any_segment_flown), airline_cancelled), allowed)"),
])
def test_other_slips(written, meant):
    assert allowed_cases([parse(written, CANCEL)], CANCEL) == allowed_cases(
        [parse(meant, CANCEL)], CANCEL)


def test_general_rules_are_short_and_block_the_same_cases():
    rules = [parse(text, CANCEL) for text in LOOSE[:4]]
    truth = dict(zip(map(str, CANCEL.cases()), gold_cases(CANCEL)))
    fixed, patterns = repair(rules, CANCEL, lambda case: truth[str(case)])
    assert {"any_segment_flown": True} in patterns
    assert len(patterns) == 5  # instead of one rule for each of the 80 loopholes
    assert mistakes(fixed, CANCEL) == {"loopholes": 0, "wrong_blocks": 0}


def test_guard_blocks_and_warns_about_contradicting_rules():
    both = [parse("allowed == airline_cancelled", CANCEL),
            parse("allowed == Not(airline_cancelled)", CANCEL)]
    assert "nothing" in Guard(both, CANCEL).warning()
    guard = Guard([parse("allowed == airline_cancelled", CANCEL)], CANCEL)
    case = CANCEL.cases()[0]
    assert guard.allows(case) == case["airline_cancelled"]
    assert guard.warning() == ""
