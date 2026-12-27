"""Local access-token management."""
import os
import secrets
from pathlib import Path


def load_access_token(token_path):
    """Read the persistent token or create it once on the first launch.

    NEXORA_ACCESS_TOKEN can be used to provide a token from the environment.
    The token file must never be committed to Git.
    """
    override = os.getenv("NEXORA_ACCESS_TOKEN")
    if override:
        if len(override) < 24:
            raise ValueError("NEXORA_ACCESS_TOKEN должен содержать минимум 24 символа.")
        return override, False

    path = Path(token_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with path.open("x", encoding="utf-8") as token_file:
            token = secrets.token_urlsafe(32)
            token_file.write(token + "\n")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass  # Windows permissions are managed by the operating system.
        return token, True
    except FileExistsError:
        token = path.read_text(encoding="utf-8").strip()
        if len(token) < 24:
            raise RuntimeError(
                f"Файл кода доступа повреждён или слишком короткий: {path}. "
                "Удалите его, чтобы создать новый код."
            )
        return token, False
