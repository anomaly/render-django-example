# Render Workflows

This guide explains how to use [Render Workflows](https://render.com/docs/workflows) within a Django context. Every component of a Django application inherits this context, which uses your settings to configure database connections, migrations, and other dependencies.

The following approach lets you run Render Workflows with full access to the Django context.

!!! note

    The code referenced in this section is in the [`wfdemo` app](https://github.com/anomaly/render-django-example/tree/master/src/wfdemo).

## Why use Workflows

Some work takes too long to run inside a web request, such as creating thousands of database rows or processing data in batches. Render Workflows runs this work as tasks on separate compute, so your web service can respond right away. A task can start subtasks, which Render runs in parallel and can retry when they fail.

To demonstrate this, we built a Django app that models a warehouse full of boxes. You can add and remove boxes, and group them by constraints such as volume and weight. Each action in the web interface starts a workflow task run. For example, adding boxes starts a task that creates each box, then two subtasks per box to create its measurements.

## Design

In this example, we demonstrate a workflow setup that lets you define multiple Workflows app instances in code. This enables you to split tasks across modules and aggregate them into a single application using [`from_workflows`](https://render.com/docs/workflows-sdk-python#workflows-from-workflows).

We then use a custom Django command to start the Workflows app so that tasks register automatically once they're deployed to Render.

The examples use version 1.x of the [Render Python SDK](https://render.com/docs/workflows-sdk-python#install). Install it with `pip install render` and import it as `render`.

## Defining workflows and tasks

In this example, our `tasks` package contains two modules: `populate` and `aggregate`. Each module defines a Render Workflows app and attaches tasks to it. The `populate` module creates boxes and their measurements:

```python
import asyncio
import math
import random

from asgiref.sync import sync_to_async
from faker import Faker
from render import TaskContext, Workflows

from wfdemo.models import Box, DimensionsMeasurement, WeightMeasurement

fake = Faker()
app = Workflows()


def populate_box() -> Box:
    """Creates an unsaved box with dummy data."""
    return Box(product_name=fake.word(), company=fake.company())


@app.task
async def populate_dimensions_measurement(ctx: TaskContext, box_id: int):
    """Creates a random dimensions measurement for a box."""
    box = await sync_to_async(Box.objects.get)(pk=box_id)
    scale_factor = math.exp(random.gauss(1, 2))
    await sync_to_async(DimensionsMeasurement.objects.create)(
        box=box,
        width_m=random.uniform(0.75, 1.25) * scale_factor,
        height_m=random.uniform(0.75, 1.25) * scale_factor,
        length_m=random.uniform(0.75, 1.25) * scale_factor,
    )


@app.task
async def populate_weight_measurement(ctx: TaskContext, box_id: int):
    """Creates a random weight measurement for a box."""
    box = await sync_to_async(Box.objects.get)(pk=box_id)
    await sync_to_async(WeightMeasurement.objects.create)(
        box=box,
        mass_kg=random.gauss(5, 2.5),
    )


@app.task
async def populate_box_datas(ctx: TaskContext, num_boxes: int):
    """Creates dummy data for a specified number of boxes in the database."""
    boxes = [populate_box() for _ in range(num_boxes)]

    # Create the boxes themselves
    await sync_to_async(Box.objects.bulk_create)(boxes)

    # Start two subtasks per box to create its measurements
    tasks = []
    for box in boxes:
        tasks.append(ctx.run(populate_dimensions_measurement, box.id))
        tasks.append(ctx.run(populate_weight_measurement, box.id))

    await asyncio.gather(*tasks)
```

`populate_box_datas` starts its subtasks with `ctx.run` and awaits them together with `asyncio.gather`, so it must be an `async def` function. Django raises `SynchronousOnlyOperation` if you call the synchronous ORM from async code, so the task wraps each ORM call in `sync_to_async`:

```python
await sync_to_async(Box.objects.bulk_create)(boxes)
```

Django 4.1 and later also has async versions of ORM methods, which work without the wrapper:

```python
await Box.objects.abulk_create(boxes)
```

You can also define a task as a plain `def` function. The SDK calls plain functions from inside its event loop, so you still need `sync_to_async` or the async ORM methods there.

## Aggregating the workflows

Next, we use [`Workflows.from_workflows`](https://render.com/docs/workflows-sdk-python#workflows-from-workflows) to construct a unified workflow registry (`app`) that aggregates tasks across modules into a single deployed application.

!!! note

    The following code snippets from the `render_workflows_worker` command are for illustrative purposes only.

```python
from render import Workflows

from wfdemo.tasks.aggregate import app as aggregate_app
from wfdemo.tasks.populate import app as populate_app

app = Workflows.from_workflows(
    aggregate_app,
    populate_app,
)
```

Finally, the command's `handle` method starts the app. Your deployment should run this Django command to register the tasks. Because Django loads the settings before it runs the command, the tasks can use the ORM.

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

We use a wrapper shell script to launch the Django command via `uv run`, which executes it in the project's virtual environment. `manage.py` then loads the settings module that `DJANGO_SETTINGS_MODULE` names. As the [Blueprint]() below shows, the workflow's build step restores packages with `uv sync --frozen`.

```sh
#!/usr/bin/env bash
# Exit on error
set -o errexit

# Modify this line as needed for your package manager (pip, poetry, etc.)
uv run python src/manage.py render_workflows_worker
```

The Render Blueprint then uses the shell script as the `startCommand`.

To ensure Django has the same context as the web application, verify that the workflow service has access to the database connection, secrets, and connection strings (e.g., a [Render Key Value](https://render.com/docs/key-value) datastore). In this Blueprint, the `django-render-demo` [environment group](https://render.com/docs/configure-environment-variables#environment-groups) provides `DJANGO_SETTINGS_MODULE` and `SECRET_KEY`, and `DATABASE_URL` comes from the database.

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
from django.views.generic import TemplateView
from render import Render

from wfdemo.forms import BoxCountForm


class AddBoxesView(TemplateView):
    template_name = "wfdemo/boxes_add.html"

    def post(self, request, *args, **kwargs):
        form = BoxCountForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form}, status=422)

        render_client = Render()
        task_run = render_client.workflows.start_task(
            _get_task_slug("populate_box_datas"), [form.cleaned_data["num_boxes"]]
        )
        return render(request, self.template_name, {"form": form, "task_run": task_run})
```

The form validates `num_boxes` before the task starts. The version in the repository uses `FormView` and also shows an error if the Render API rejects the request.

!!! warning

    Django provides a shortcut function named `render` to render templates and return HTTP responses. Avoid shadowing this shortcut by assigning the `Render` API client to a variable named `render`.

### API key

`Render()` reads a [Render API key](https://render.com/docs/api-keys) from the `RENDER_API_KEY` environment variable. The Blueprint declares this variable on the web service with `sync: false`, so the Dashboard asks you for the value when you create the Blueprint:

```yaml
- key: RENDER_API_KEY
  sync: false
```

### Task identifiers

On Render, a task identifier has the format `{workflow-slug}/{task-name}`. The `_get_task_slug` helper adds the workflow slug to the task name whenever the `WORKFLOW_SLUG` setting has a value:

```python
from django.conf import settings


def _get_task_slug(task_name: str) -> str:
    """Return the identifier used to start a workflow task."""
    workflow_slug = getattr(settings, "WORKFLOW_SLUG", None)
    if workflow_slug:
        return f"{workflow_slug}/{task_name}"
    return task_name
```

Use the task name alone only in local development. `base.py` sets `WORKFLOW_SLUG` to `None` for local development, and `render.py` reads it from the environment. Render can add a suffix to the workflow slug, so the Blueprint sets `WORKFLOW_SLUG` on the web service from the workflow service:

```yaml
- key: WORKFLOW_SLUG
  fromService:
    type: workflow
    name: django-render-demo-workflows
    property: slug
```
