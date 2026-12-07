"""Run behind the supplied local Nginx proxy, never on a public interface."""

bind = "127.0.0.1:8000"
workers = 3
threads = 2
timeout = 60
graceful_timeout = 30
keepalive = 5
max_requests = 1000
max_requests_jitter = 100
accesslog = None  # Capability URLs must not be recorded in access logs.
errorlog = "-"
loglevel = "warning"
capture_output = True
forwarded_allow_ips = "127.0.0.1,::1"
