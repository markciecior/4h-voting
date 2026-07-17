#!/bin/bash

python3 manage.py migrate

#If the return code isn't 0, there was an error (the database probably was not ready).
#Exit this script with a non-zero error code.
#That will cause the docker stack to kill this container and launch another one.
#By then, the database will probably be ready
if [ ! $? -eq 0 ]
then
  echo No database!
  exit 1
fi

python3 manage.py collectstatic --clear --noinput
python3 manage.py collectstatic --noinput

touch /srv/logs/gunicorn-error.log
touch /srv/logs/gunicorn-access.log
touch /srv/logs/django.log
chmod +w /srv/logs/*.log

#Gunicorn is the WSGI server that calls the Django python code
echo Starting Gunicorn
exec gunicorn mysite.wsgi:application \
        --bind 0.0.0.0:8000 \
        --workers 3 \
        --log-level=info \
        --log-file=/srv/logs/gunicorn-error.log \
        --access-logfile=/srv/logs/gunicorn-access.log
