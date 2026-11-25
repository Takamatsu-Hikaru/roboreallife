from rrl.subjects.home_workflow import Workflow


class Reference(Workflow):
    name = "reference"


class FixedRoute(Workflow):
    name = "fixed_route"
    fixed = True
