# Render Workflows

This guide explains how to use [Render Workflows](https://render.com/docs/workflows) within a Django context. Every component of a Django application inherits this context, which uses your settings to configure database connections, migrations, and other dependencies.

The following approach lets you run Render Workflows with full access to the Django context.

!!! note

    The code referenced in this section can be found in the `wfdemo` app in `src/wfdemo`.

## Problem domain

To demonstrate Render Workflows, we created a simple Django app that models a warehouse full of boxes. This application allows you to populate the warehouse with boxes, remove boxes, and reorganize those boxes using various constraints. Each action in the web interface triggers a workflow run, which uses a combination of tasks and subtasks.

## Design

In this example, we demonstrate a workflow setup that lets you define multiple Workflows app instances in code. This enables you to split tasks across modules and aggregate them into a single application using [`from_workflows`](https://render.com/docs/workflows-sdk-python#workflows-from-workflows).

We then use a custom Django command to start the Workflows app so that tasks register automatically once they're deployed to Render.

## Defining workflows and tasks

In this example, our `tasks` package contains two modules: `populate` and `aggregate`. Each module defines a Render Workflows app and attaches tasks to it.

```python
from asgiref.sync import sync_to_async

from render_sdk import (
    TaskContext,
    Workflows,
)

app = Workflows()

async def populate_box() -> Box:
    """Creates dummy data for a box."""
    return Box(
        product_name=fake.word(),
        company=fake.company()
    )

@app.task
async def populate_box_datas(ctx: TaskContext, num_boxes: int):
    """Creates dummy data for a specified number of boxes in the database."""
    # with logfire.span("Populating box data"):
    #     logfire.info("Populating box datas", num_boxes=num_boxes)
    boxes = [await populate_box() for _ in range(num_boxes)]

    # Create the boxes themselves
    await sync_to_async(Box.objects.bulk_create)(boxes)

    # Create the box measurements
    tasks = []
    for box in boxes:
        tasks.append(ctx.run(populate_dimensions_measurement, box.id))
        tasks.append(ctx.run(populate_weight_measurement, box.id))

    await asyncio.gather(*tasks)
```

Because Render Workflows tasks run asynchronously, you must use `sync_to_async` to execute synchronous code such as Django ORM operations. In the example above, we create several `Box` objects and bulk insert them:

```python
await sync_to_async(Box.objects.bulk_create)(boxes)
```

## Aggregating the workflows

Next, we use [`Workflows.from_workflows`](https://render.com/docs/workflows-sdk-python#workflows-from-workflows) to construct a unified workflow registry (`app`) that aggregates tasks across modules into a single deployed application.

!!! note

    The following code snippets from the `render_workflows_worker` command are for illustrative purposes only.

```python
from render_sdk import Workflows

from wfdemo.tasks.aggregate import app as aggregate_app
from wfdemo.tasks.populate import app as populate_app

app = Workflows.from_workflows(
    aggregate_app,
    populate_app,
)
```

Finally, the command's `handle` method starts the app. Your deployment should run this Django command to register the tasks.

```python
from django.core.management.base import BaseCommand

class Command(BaseCommand):
    """
    Runs render workflow worker with the ability to provide the
    Django context to the commands
    """

    def handle(self, *args, **options):
        app.start()
```

## Putting it together

We use a wrapper shell script to launch the Django command via `uv`. Launching the command via `uv` ensures that the correct Python environment, dependencies, and Django context are properly loaded for the management command before starting the worker. As shown in the Blueprint below, the build step for the workflows simply restores packages using `uv sync --frozen`.

```sh
#!/usr/bin/env bash
# Exit on error
set -o errexit

# Modify this line as needed for your package manager (pip, poetry, etc.)
uv run python src/manage.py render_workflows_worker
```

The Render Blueprint then uses the shell script as the `startCommand`.

To ensure Django has the same context as the web application, verify that the workflow service has access to the database connection, secrets, and connection strings (e.g., a key-value store).

```yaml
  - type: workflow
    name: django-render-demo-workflows
    runtime: python
    region: singapore
    repo: https://github.com/anomaly/render-django-example.git
    buildCommand: "uv sync --frozen"
    startCommand: "./bin/run_workflows.sh"
    envVars:
      - fromGroup: django-render-demo
      - key: PYTHON_VERSION
        value: 3.14.3
      - key: DATABASE_URL
        fromDatabase:
          name: django-render-demo-db
          property: connectionString
```

## Kicking off the workflows from Django views

You can trigger workflows from your Django views using the `Render` client. Because Django views are synchronous by default, call synchronous functions to start the tasks.

```python
from django.shortcuts import render
from render import Render

class AddBoxesView(TemplateView):
    template_name = "wfdemo/boxes_add.html"

    def post(self, request, *args, **kwargs):
        num_boxes = int(request.POST.get("num_boxes"))
        # Careful not to call this variable render
        # otherwise the template renderer will stop working
        render_client = Render()
        task_run = render_client.workflows.start_task(
            _get_task_slug("populate_box_datas"), [num_boxes])
        return render(request, self.template_name, {"task_run": task_run})
```

!!! warning

    Your web server instance needs access to a [Render API key](https://render.com/docs/api-keys).

The `_get_task_slug` helper prefixes the task name with the workflow slug when running on Render.
Render can add a suffix to the slug, so the Blueprint sets `WORKFLOW_SLUG` on the web service from the workflow service:

```python
def _get_task_slug(task_name: str) -> str:
    """Return the identifier used to start a workflow task.
    """
    if settings.WORKFLOW_SLUG:
        return f"{settings.WORKFLOW_SLUG}/{task_name}"
    return task_name
```

!!! warning

    Django provides a shortcut function named `render` to render templates and return HTTP responses. Avoid shadowing this shortcut by assigning the `Render` API client to a variable named `render`.
