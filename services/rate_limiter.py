import time
from typing import Dict

class RateLimiter:
    """
    Per-service rate limit tracker that monitors cooldowns based on Retry-After headers
    or JSON responses from HTTP 429 status codes.
    """
    def __init__(self):
        self._cooldowns: Dict[str, float] = {}

    def is_limited(self, service: str) -> bool:
        """Checks if a service is currently rate-limited."""
        expiry = self._cooldowns.get(service, 0)
        return time.time() < expiry

    def get_wait_time(self, service: str) -> float:
        """Returns remaining seconds until the rate limit clears, or 0.0 if not limited."""
        expiry = self._cooldowns.get(service, 0)
        rem = expiry - time.time()
        return max(0.0, rem)

    def record_limit(self, service: str, retry_after: float):
        """Records a rate limit cooldown for the specified service."""
        # Ensure at least a 1-second cooldown if retry_after is 0 or missing
        duration = max(1.0, float(retry_after))
        self._cooldowns[service] = time.time() + duration
        print(f"[RATE_LIMIT] Service '{service}' is rate-limited! Pausing requests for {duration:.1f}s.")

    def clear_limit(self, service: str):
        """Manually clears a rate limit for a service."""
        if service in self._cooldowns:
            del self._cooldowns[service]

# Global shared rate limiter instance
rate_limiter = RateLimiter()
