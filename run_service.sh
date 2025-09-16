#!/bin/sh
ps ax|grep gunicorn
pkill gunicorn
gunicorn --config run_config.py main:app
ps ax|grep gunicorn
