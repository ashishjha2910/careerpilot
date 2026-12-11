"""Print fresh values for SECRET_KEY and TOKEN_ENCRYPTION_KEY. Standard library only.

    python scripts/generate_secrets.py
"""

import base64
import os
import secrets

print(f"SECRET_KEY={secrets.token_urlsafe(48)}")
# A Fernet key is 32 random bytes, urlsafe-base64 encoded.
print(f"TOKEN_ENCRYPTION_KEY={base64.urlsafe_b64encode(os.urandom(32)).decode()}")
