"""Communication with the local Ollama service."""
import requests


class AssistantError(Exception):
    """A safe, user-facing assistant error."""


def ask_ollama(message, settings):
    url = settings["ollama_url"] + "/api/chat"
    payload = {
        "model": settings["model"],
        "messages": [
            {
                "role": "system",
                "content": (
                    "Ты NEXORA — самостоятельный ИИ-помощник со спокойным, "
                    "живым и рассудительным характером. Будь честной: не "
                    "выдавай догадки за факты, аргументированно возражай, "
                    "если пользователь ошибается. Не утверждай, что выполнила "
                    "действия на компьютере, если инструмент этого не сделал."
                ),
            },
            {"role": "user", "content": message},
        ],
        "stream": False,
    }

    try:
        response = requests.post(
            url, json=payload, timeout=settings["ollama_timeout"]
        )
        response.raise_for_status()
        data = response.json()
        answer = data.get("message", {}).get("content")
        if not isinstance(answer, str) or not answer.strip():
            raise AssistantError("Ollama вернула пустой ответ.")
        return answer.strip()
    except requests.Timeout as exc:
        raise AssistantError("Ollama не успела ответить. Попробуйте ещё раз.") from exc
    except requests.ConnectionError as exc:
        raise AssistantError(
            "Не удалось подключиться к Ollama. Проверьте, запущена ли она."
        ) from exc
    except requests.HTTPError as exc:
        raise AssistantError(
            "Ollama вернула ошибку. Проверьте установленную модель и её имя."
        ) from exc
    except (ValueError, KeyError) as exc:
        raise AssistantError("Не удалось разобрать ответ Ollama.") from exc
