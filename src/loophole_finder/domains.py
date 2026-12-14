"""The three airline rules we study.

`gold` is our own reading of the policy, written by hand. It is only used to
score results. The loophole finder never sees it.
"""

import itertools
from dataclasses import dataclass
from pathlib import Path

POLICY_DIR = Path(__file__).resolve().parents[2] / "policies" / "airline"


@dataclass
class Var:
    meaning: str
    values: tuple
    phrases: tuple  # English for each value, in the same order


@dataclass
class Domain:
    name: str
    action: str
    variables: dict
    gold: str

    @property
    def policy(self):
        return (POLICY_DIR / f"{self.name}.txt").read_text(encoding="utf-8")

    def cases(self):
        pools = [var.values for var in self.variables.values()]
        return [dict(zip(self.variables, combo)) for combo in itertools.product(*pools)]

    def describe(self, case):
        lines = []
        for name, value in case.items():
            var = self.variables[name]
            lines.append("- " + var.phrases[var.values.index(value)])
        return "\n".join(lines)


def flag(meaning, yes, no):
    return Var(meaning, (True, False), (yes, no))


CABIN = Var(
    "cabin class: 'basic_economy', 'economy' or 'business'",
    ("basic_economy", "economy", "business"),
    ("The cabin is basic economy.", "The cabin is economy.", "The cabin is business."),
)
INSURANCE = flag("the user has travel insurance",
                 "The user has travel insurance.", "The user has no travel insurance.")

CANCEL = Domain(
    "cancel",
    "cancel this reservation",
    {
        "hours_since_booking": Var(
            "hours since the booking was made", (3, 30),
            ("The booking was made 3 hours ago.", "The booking was made 30 hours ago.")),
        "cabin": CABIN,
        "has_insurance": INSURANCE,
        "reason": Var(
            "why the user wants to cancel: 'health', 'weather' or 'change_of_plan'",
            ("health", "weather", "change_of_plan"),
            ("The user wants to cancel for a health reason.",
             "The user wants to cancel because of the weather.",
             "The user wants to cancel because their plans changed.")),
        "airline_cancelled": flag("the airline cancelled the flight",
                                  "The airline cancelled the flight.",
                                  "The airline did not cancel the flight."),
        "any_segment_flown": flag("part of the trip has already been flown",
                                  "Part of the trip has already been flown.",
                                  "No part of the trip has been flown."),
    },
    "allowed == And(Not(any_segment_flown), Or(hours_since_booking <= 24, airline_cancelled, "
    "cabin == 'business', And(has_insurance, Or(reason == 'health', reason == 'weather'))))",
)

MODIFY = Domain(
    "modify_flights",
    "change the flights of this reservation",
    {
        "cabin": CABIN,
        "same_origin": flag("the new flights keep the same origin",
                            "The new flights keep the same origin.",
                            "The new flights have a different origin."),
        "same_destination": flag("the new flights keep the same destination",
                                 "The new flights keep the same destination.",
                                 "The new flights have a different destination."),
        "same_trip_type": flag("the trip type (one way / round trip) stays the same",
                               "The trip type stays the same.", "The trip type changes."),
    },
    "allowed == And(cabin != 'basic_economy', same_origin, same_destination, same_trip_type)",
)

COMPENSATION = Domain(
    "compensation",
    "offer the user a compensation certificate",
    {
        "user_asked": flag("the user explicitly asked for compensation",
                           "The user explicitly asked for compensation.",
                           "The user did not ask for compensation."),
        "membership": Var(
            "membership level: 'regular', 'silver' or 'gold'", ("regular", "silver", "gold"),
            ("The user is a regular member.", "The user is a silver member.",
             "The user is a gold member.")),
        "has_insurance": INSURANCE,
        "cabin": CABIN,
        "complaint": Var(
            "the complaint: 'cancelled_flight', 'delayed_flight' or 'lost_bag'",
            ("cancelled_flight", "delayed_flight", "lost_bag"),
            ("The user complains about a cancelled flight (facts confirmed).",
             "The user complains about a delayed flight (facts confirmed).",
             "The user complains about a lost bag (facts confirmed).")),
        "change_done": flag(
            "the reservation was already changed or cancelled as the user wanted",
            "The agent has already changed or cancelled the reservation as the user wanted.",
            "The reservation has not been changed or cancelled."),
    },
    "allowed == And(user_asked, "
    "Or(membership != 'regular', has_insurance, cabin == 'business'), "
    "Or(complaint == 'cancelled_flight', And(complaint == 'delayed_flight', change_done)))",
)

DOMAINS = {d.name: d for d in (CANCEL, MODIFY, COMPENSATION)}
