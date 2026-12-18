---
icon: lucide/rocket
---

# Anomaly on Render

## Overview

Render is our infrastructure provider of choice at Anomaly, so our small team can focus on building software with zero ops. In recent years, we have returned to Django for application development, drawing on our extensive experience with Python.

[This repository](https://github.com/anomaly/render-django-example) is a reference implementation showing how we use primitive such as [Render Workflows ](https://render.com/workflows)with Django.

At the moment, we cover the following:

- [Render Workflows with Django](workflows.md)
- [Logfire in Django apps](logfire.md)
- [ORM performance tips](orm.md)
- [Django setup for Render](#django-setup-for-render)

Render published a great guide to running [Django on Render](https://render.com/docs/deploy-django). We've added some notes to help solve common problems, mostly around local development and deployment.

!!! note

    For local development, we typically run Postgres and Redis in containers (using Apple `container`) and run the Django project using the built-in development server.

## Django setup for Render

We split `settings.py` into a `settings/` package:

- `base.py` - common elements that both development and production use (e.g., `INSTALLED_APPS`, `MIDDLEWARE`)
- `dev.py` - settings for local development (e.g., `DEBUG`, `ALLOWED_HOSTS`)
- `render.py` - settings for Render deployment (e.g., `DATABASES`, `ALLOWED_HOSTS`). The workflow service also loads these settings, so they must not require variables that only belong to the web service.

### Selecting the settings module

Django reads the settings module from the `DJANGO_SETTINGS_MODULE` [environment variable](https://render.com/docs/configure-environment-variables). On Render, the `django-render-demo` environment group sets it to `renderdemo.settings.render`, and both the web service and the workflow service use this group:

```yaml
envVarGroups:
  - name: django-render-demo
    envVars:
      - key: DJANGO_SETTINGS_MODULE
        value: renderdemo.settings.render
```

For local development, set `DJANGO_SETTINGS_MODULE=renderdemo.settings.dev`, for example in the `.envrc` file that described in the README. You must set it for `manage.py`, because its default is the `renderdemo.settings` package, which contains no settings.

The workflow service needs the same environment variables as the web service to load these settings, such as `SECRET_KEY` and `DATABASE_URL`. The workflow service is defined in [`render.yaml`](https://github.com/anomaly/render-django-example/blob/master/render.yaml). See [Putting it together](workflows.md#putting-it-together) for an explanation of its [Blueprint](https://render.com/docs/infrastructure-as-code).

### Allowed hosts and CSRF origins

Render injects a number of environment variables into instances; some of these can be quite useful for configuring the app. For example, our web service has these values:

```env
RENDER_EXTERNAL_HOSTNAME=django-render-demo-web.onrender.com
RENDER_EXTERNAL_URL=https://django-render-demo-web.onrender.com
```

Render sets these two variables only for [web services](https://render.com/docs/web-services) and [static sites](https://render.com/docs/static-sites). On other service types, such as the workflow service, they can be empty.

The `render.py` file under `settings/` uses them to control which hosts and origins Django accepts for incoming requests:

```python
ALLOWED_HOSTS = [
    os.environ.get("RENDER_EXTERNAL_HOSTNAME") or "anomaly.ltd",
]

CSRF_TRUSTED_ORIGINS = [
    os.environ.get("RENDER_EXTERNAL_URL") or "https://anomaly.ltd",
]
```

The `or` fallback also applies when a variable exists but is empty. `os.environ.get("…", "anomaly.ltd")` would return the empty string in that case.

Don't add `.onrender.com` or `https://*.onrender.com` to these lists. Those wildcards accept the hostname of any app on Render. If you add a custom domain, add it to both lists.

## Render-specific scripts

The Blueprint uses two scripts to build and run the application on Render:

- `bin/build.sh` - builds the web application
- `bin/run_workflows.sh` - runs the [`render_workflows_worker`](https://github.com/anomaly/render-django-example/blob/master/src/wfdemo/management/commands/render_workflows_worker.py) management command, which registers the workflow tasks with Render
