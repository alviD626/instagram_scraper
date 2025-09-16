daemon = True
bind = '0.0.0.0:6000'
worker_class = 'uvicorn.workers.UvicornWorker'
loglevel = 'info'
accesslog = 'access.log'
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'
errorlog = 'error.log'
capture_output = True