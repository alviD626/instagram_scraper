#!/bin/sh
ps ax|grep gunicorn
pkill gunicorn
ps ax|grep gunicorn
