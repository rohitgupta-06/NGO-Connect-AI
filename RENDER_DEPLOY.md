# Deploy to Render

This repository includes a Render Blueprint in `render.yaml`. To deploy:

1. Sign in to Render and connect your GitHub account if you have not already.
2. Choose **New + → Blueprint**, select the private
   `rohitgupta-06/NGO-Connect-AI` repository, and approve Render's access if
   prompted.
3. Apply the Blueprint. It creates a Django web service and a PostgreSQL
   database, installs dependencies, collects static files, and applies Django
   migrations.
4. Wait for the first deploy to finish, then open the service URL ending in
   `.onrender.com`.

The Blueprint uses Render's Free plans for a demo. Free web services sleep
after inactivity and can take around a minute to wake. Free PostgreSQL databases
expire 30 days after creation. They are not suitable for production data.

The local SQLite database and its demo accounts are intentionally not uploaded.
The new PostgreSQL database starts empty; create a Django admin account from the
Render Shell with `python manage.py createsuperuser` if needed.

Uploaded images are stored on the web service's temporary filesystem and can be
lost on restart or deploy. For persistent uploads, use a paid persistent disk or
an external media storage service before relying on uploaded content.

Render generates `DJANGO_SECRET_KEY` and sets production mode through the
Blueprint. If you add a custom domain later, add it to `DJANGO_ALLOWED_HOSTS`
in the Render environment settings as well.
