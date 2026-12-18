import logging
from dataclasses import asdict

from django.views.generic import FormView, TemplateView
from django.conf import settings

from render import Render
from render.client.errors import RenderError

from wfdemo.forms import BoxCountForm, ConstraintsForm
from wfdemo.models import Box
from wfdemo.tasks.aggregate import GroupingConstraints

logger = logging.getLogger(__name__)

def _get_task_slug(task_name: str) -> str:
    """Return the identifier used to start a workflow task.

    On Render, the identifier has the format "{workflow-slug}/{task-name}".
    Local development uses the task name only.
    """
    workflow_slug = getattr(settings, "WORKFLOW_SLUG", None)
    if workflow_slug:
        return f"{workflow_slug}/{task_name}"
    return task_name

class StartTaskFormView(FormView):
    """Validate the form, start a workflow task, and render the template again.

    Invalid input gets status 422. If the Render API rejects the request, the
    view logs the error and shows it on the page with status 502.
    """

    task_name: str

    def get_task_input(self, form) -> list:
        raise NotImplementedError

    def form_valid(self, form):
        try:
            task_run = Render().workflows.start_task(
                _get_task_slug(self.task_name), self.get_task_input(form)
            )
        except RenderError:
            logger.exception("Could not start workflow task %s", self.task_name)
            return self.render_to_response(
                self.get_context_data(
                    form=form, error="Could not start the workflow task. Try again later."
                ),
                status=502,
            )
        return self.render_to_response(self.get_context_data(form=form, task_run=task_run))

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form), status=422)

class AddBoxesView(StartTaskFormView):
    template_name = "wfdemo/boxes_add.html"
    form_class = BoxCountForm
    task_name = "populate_box_datas"

    def get_task_input(self, form) -> list:
        return [form.cleaned_data["num_boxes"]]

class RemoveBoxesView(StartTaskFormView):
    template_name = "wfdemo/boxes_remove.html"
    form_class = BoxCountForm
    task_name = "cull_box_datas"

    def get_task_input(self, form) -> list:
        return [form.cleaned_data["num_boxes"]]

class ConstraintsView(StartTaskFormView):
    template_name = "wfdemo/constraints.html"
    form_class = ConstraintsForm
    task_name = "group_boxes"

    def get_task_input(self, form) -> list:
        data = form.cleaned_data
        size = data["constraints_size"]
        constraints = GroupingConstraints(
            group_size = size,
            target_total_volume = data["constraints_volume"] * size,
            target_total_mass = data["constraints_weight"] * size,
            target_total_surface_area = data["constraints_surface_area"] * size,
            leeway = data["constraints_leeway"]
        )
        return [asdict(constraints)]

class ShowBoxesView(TemplateView):
    template_name = "wfdemo/boxes_list.html"

    def get_context_data(self, **kwargs):
        return {"boxes": Box.objects.all()}

class Rootview(TemplateView):
    template_name = "wfdemo/index.html"
