"""External / mini-program client helpers (HMAC + typed wrappers).

Demo credentials only — never ship real keys.
"""

from zzgate.clients.hmac_sign import (
    HmacSigner,
    build_signed_headers,
    canonical_string,
)
from zzgate.clients.orders import OrdersClient, OrdersClientError

__all__ = [
    "HmacSigner",
    "OrdersClient",
    "OrdersClientError",
    "build_signed_headers",
    "canonical_string",
]
