"""Client for the test gateway's fault-injection and request-log endpoints."""
import time

import requests


class GatewayControl:
    def __init__(self, gateway_url):
        self.url = gateway_url

    def faults(self, rules):
        """rules: [{"path_prefix": "/rest/v1/rpc/x", "delay_ms": 2000, "status": 500, "times": 1, "method": "POST"}]"""
        requests.post(self.url + "/__test__/faults", json=rules, timeout=10).raise_for_status()

    def requests(self):
        return requests.get(self.url + "/__test__/requests", timeout=10).json()

    def count(self, path, method=None):
        return sum(1 for r in self.requests() if r["path"] == path and (method is None or r["method"] == method))

    def wait_for(self, path, minimum=1, timeout=15, method=None):
        """Wait until the gateway has *completed* at least `minimum` requests to `path`."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.count(path, method) >= minimum:
                return True
            time.sleep(0.05)
        raise AssertionError(f"gateway did not complete {minimum} request(s) to {path} within {timeout}s")
