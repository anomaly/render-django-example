from dataclasses import asdict

from django.shortcuts import render
from django.views.generic import TemplateView

from render import Render
from render_sdk import TaskContext
from wrapt import async_to_sync

from wfdemo.models import Box
from wfdemo.tasks.aggregate import GroupingConstraints

class AddBoxesView(TemplateView):
    template_name = "wfdemo/boxes_add.html"

    def post(self, request, *args, **kwargs):
        num_boxes = int(request.POST.get("num_boxes"))
        render_client = Render()
        task_run = render_client.workflows.start_task(
            "populate_box_datas", [num_boxes])
        return render(request, self.template_name, {"task_run": task_run})

class RemoveBoxesView(TemplateView):
    template_name = "wfdemo/boxes_remove.html"

    def post(self, request, *args, **kwargs):
        num_boxes = int(request.POST.get("num_boxes"))
        render_client = Render()
        task_run = render_client.workflows.start_task(
            "cull_box_datas", [num_boxes])
        return render(request, self.template_name, {"task_run": task_run})

class ConstraintsView(TemplateView):
    template_name = "wfdemo/constraints.html"

class ShowBoxesView(TemplateView):
    template_name = "wfdemo/boxes_list.html"

    def get_context_data(self, **kwargs):
        return {"boxes": Box.objects.all()}

class GroupBoxesView(TemplateView):
    template_name = "wfdemo/boxes_group_list.html"

    def post(self, request, *args, **kwargs):
        constraints_size = int(request.POST.get("constraints_size"))
        constraints_volume = float(request.POST.get("constraints_volume"))
        constraints_weight = float(request.POST.get("constraints_weight"))
        constraints_surface_area = float(request.POST.get("constraints_surface_area"))
        constraints_leeway = float(request.POST.get("constraints_leeway"))

        constraints = GroupingConstraints(
            group_size = constraints_size,
            target_total_volume = constraints_volume * constraints_size,
            target_total_mass = constraints_weight * constraints_size,
            target_total_surface_area = constraints_surface_area * constraints_size,
            leeway = constraints_leeway
        )

        render_client = Render()
        details = render_client.workflows.start_task(
            "group_boxes", [asdict(constraints)]
        )

        return render(request, self.template_name, {"task_run": details})

class Rootview(TemplateView):
    template_name = "wfdemo/index.html"
