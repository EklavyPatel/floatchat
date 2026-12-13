from datetime import date
import json
from pathlib import Path

import pytest

from apps.api.conversation import limited_plan
from packages.ocean.contracts import Filters

EVAL_CASES=json.loads(Path(__file__).with_name("evaluation.json").read_text())


@pytest.mark.parametrize("message,context,action,variables,start",EVAL_CASES)
def test_plan_evaluation(message,context,action,variables,start):
    current=Filters(periods=[{"start":"2023-01-01","end_exclusive":"2023-02-01"}]) if context else None
    plan=limited_plan(message,current,date(2026,12,12))
    assert plan.action==action
    assert plan.variables==variables
    assert (plan.periods[0][0] if plan.periods else None)==start

    if message.endswith("July 2019 to 500 m"):
        assert (plan.depth_min,plan.depth_max)==(0,500)
