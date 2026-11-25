from rrl.subjects.home_workflow import Workflow


class Reference(Workflow):
    name = "reference"
    setting = "reset"


class FixedRoute(Workflow):
    name = "fixed_route"
    setting = "reset"
    fixed = True
