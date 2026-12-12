---
icon: lucide/rocket
---

# Anomaly on Render

## Overview

Render is Anomaly's infrastructure provider of choice, enabling our small team to focus on building software with zero ops. In recent years, Anomaly has revisited the choice to use Django for application development, drawing on our extensive experience with Python.

[This repository](https://github.com/anomaly/render-django-example) is a reference implementation of the Django-specific ways we use features like Render Workflows.

At the moment, we cover the following:

- [How to use Render Workflows with Django](workflows.md)
- [Working with Logfire in Django apps](logfire.md)
- [ORM performance wisdom](orm.md)
- [Django setup for Render](#django-setup-for-render)

Render publishes a great guide to running [Django on Render](https://render.com/docs/deploy-django). We've added some notes to help solve common problems, mostly around local development and deployment.

!!! note

    For local development, we typically run Postgres and Redis in containers (using Apple `container`) and run the Django project using the built-in development server.

## Django setup for Render

Our `settings.py` is turned into a package:

- `base.py` - common elements that both development and production use (e.g., `INSTALLED_APPS`, `MIDDLEWARE`)
- `dev.py` - settings for local development (e.g., `DEBUG`, `ALLOWED_HOSTS`)
- `render.py` - settings for Render deployment (e.g., `DATABASES`, `ALLOWED_HOSTS`). Since the workflows runtime will use these settings, there are a few particular things we have to do so it can boot up without the need for running the web server.

Render injects a number of environment variables into instances; some of these can be quite useful for configuring the app. Note the following from our web server instance:

```env
RENDER_EXTERNAL_HOSTNAME=django-render-demo-web.onrender.com
RENDER_EXTERNAL_URL=https://django-render-demo-web.onrender.com
RENDER_SERVICE_NAME=django-render-demo-web
```

The `render.py` file under `settings/` has the following settings, which will ensure that the Django app loads properly:

```python
ALLOWED_HOSTS = [
    os.environ.get("RENDER_EXTERNAL_HOSTNAME", "anomaly.ltd"),
    ".onrender.com",
]

# CSRF settings for development with ngrok
CSRF_TRUSTED_ORIGINS = [
    os.environ.get("RENDER_EXTERNAL_URL", "https://www.anomaly.ltd"),
    "https://*.onrender.com",
]

if os.environ.get("RENDER_EXTERNAL_URL"):
    CSRF_TRUSTED_ORIGINS.append(os.environ.get("RENDER_EXTERNAL_URL"))
```

## Render-specific scripts

This repository contains a few scripts that build and run various parts of the application on Render:

- `bin/build.sh` - builds the web application
- `bin/run_workflows.sh` - runs the Django command to run workflows
