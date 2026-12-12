# Django sample for Render

> A Django template for Render

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/anomaly/render-django-example)

This is a sample Django project that demonstrates the use of Render technologies inside of the Django context. In particular it seeks to demonstrate:

- Settings for development and deployment into Render
- Workflow Tasks accessing the Django ORM
- A Django management command that can trigger the worker

We also include:

- A minimal `blueprint` to deploy this project to Render
- Instructions for running the project locally

## Problem context

To demonstrate the use of Workflows to run `tasks` and `sub tasks` we've outlined the the following scenario:

- Create a list of dummy data for the cardboard boxes. (Each box has dimensions and a weight.)
- Group the boxes together into collections of size N (N is user-specified.).
- Ensure that the total volume of a group candidate closely matches a user-specified threshold.
- Ensure that the total weight of a group candidate does not exceed a user-specified threshold.
- Put outlier boxes which weren't cleanly grouped into the outlier bin.

## Deploy to Render

The web service starts workflow task runs through the Render API, so it needs a Render API key. You do not need a key to run the project locally.

1. Create an API key on the **Account Settings** page in the Render Dashboard. Restrict the key to the workspace you deploy into, and give it these permissions:
   - **Workflows**: Read
   - **Run workflow tasks**: Run
2. Deploy the Blueprint. When Render asks for values, set `RENDER_API_KEY` to the key from step 1.

The Blueprint sets `WORKFLOW_SLUG` on the web service from the workflow service's slug.

## Setup for development

Install before you begin:

- [Taskfile](https://taskfile.dev/)
- [direnv](https://direnv.net/)
- [uv](https://docs.astral.sh/uv/)
- [Render SDK](https://pypi.org/project/render-sdk/)

You will also require:

- Postgres

`direnv` automatically loads and unloads environment variables from your `.envrc` file on your current directory. Install this via `brew`:

```bash
brew install direnv
```

Each time you modify `.envrc`, run `direnv allow` to reload the environment variables.

We use `uv` to manage Python dependencies. Install it and sync the dependencies:

```bash
brew install uv
uv sync
```

`Taskfile` is a cross-platform task runner and builder tool. Install it via `brew` and use it to run tasks defined in `Taskfile.yaml`.

```bash
brew install go-task/tap/go-task
brew install go-task
task # will show you the available tasks
```

You will require the Render CLI to assist with your developing Render Workflows, install it with the handy `brew` command below.

```bash
brew install render
```

Make sure you create a databae for your project and `GRANT` the necessary privileges to the `postgres` user.

```psql
CREATE DATABASE django;
GRANT ALL PRIVILEGES ON DATABASE django TO postgres;
```

> Django migration should populate the tables required

Use this template for a `.envrc` file and adjust the values as needed:

```envrc
export DJANGO_SETTINGS_MODULE=renderdemo.settings.dev
export POSTGRES_DB=django
export POSTGRES_HOST=localhost
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=postgres
export POSTGRES_PORT=5432

# Always set this for Render workflows to run locally
export RENDER_USE_LOCAL_DEV=true
```

Use the following `task` commands to run the servers locally:

- `dev:run` - run the Django development server
- `dev:render:worker` - run the render worker

These are useful to peek into the queues:

- `dev:render:console` - run the render console

## Django project structure

- `renderdemo/` - the Django app
- `wfdemo` - Render workflow demonstration

## Resources

- [Deploy a Django App on Render](https://render.com/docs/deploy-django)
- [Pydantic Agents](https://github.com/Ho1yShif/pydantic-agents-workflows) by [@Ho1yShif](https://github.com/Ho1yShif)
- [Webhook workflow](https://github.com/render-examples/webhook-workflow) - demo project by Render crew
