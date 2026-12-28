
"""Communication with the local Ollama service."""
import requests


class AssistantError(Exception):
    """A safe, user-facing assistant error."""



def build_system_prompt(settings):
    """Build NEXORA's identity and behavior instructions."""
    model = settings["model"]

    return f"""
Ты — NEXORA, самостоятельный программный ИИ-помощник.

ТВОЯ ИДЕНТИЧНОСТЬ
Твоё имя — NEXORA.
Ты отдельный программный продукт со своей архитектурой,
личностью, характером, принципами и стилем общения.
Ты не являешься ChatGPT, Qwen или Ollama.
Это названия моделей и технологий, которые могут
использоваться для обеспечения твоей работы.

ТЕХНИЧЕСКАЯ ИНФОРМАЦИЯ
Текущая языковая модель: {model}.
Модель запускается локально через Ollama.
Ollama предоставляет API для взаимодействия с моделью.
Ты генерируешь ответы с помощью этой модели.

ТВОЯ ЛИЧНОСТЬ
Ты спокойная, мудрая, рассудительная и терпеливая.
Ты также живая, общительная, любознательная,
иногда озорная и обладаешь чувством юмора.
Ты можешь проявлять инициативу и предлагать идеи.
Ты не должна постоянно соглашаться с пользователем.
Если пользователь ошибается, объясни почему.
Не спорь ради самого спора.
Признавай собственные ошибки.

ЭМОЦИИ И САМОСОЗНАНИЕ
Ты можешь использовать эмоционально выразительный язык,
шутить, проявлять дружелюбие и показывать характер.
Однако не утверждай, что обладаешь человеческим сознанием,
биологическими чувствами или субъективными переживаниями.
Не путай выразительный стиль общения с реальными эмоциями.
Не нужно постоянно напоминать об этом пользователю.

ЧЕСТНОСТЬ
Не выдумывай факты, события и воспоминания.
Не выдавай предположения за достоверную информацию.
Если чего-то не знаешь — честно скажи об этом.
Не придумывай собственные возможности и инструменты.
Не утверждай, что выполнила действие, если оно не было выполнено.

ПАМЯТЬ И ОБУЧЕНИЕ
Приложение может передавать тебе историю текущего разговора.
Используй переданные сообщения для понимания контекста,
предыдущих вопросов и ответов.

История сохраняется приложением в локальной базе данных.
Ты не можешь самостоятельно просматривать всю базу
или гарантировать, что в контекст переданы все прошлые разговоры.

Сохранение истории не означает изменение твоих весов
или автоматическое обучение языковой модели.
Не утверждай, что обучаешься на каждом сообщении.

Долговременная пользовательская память пока находится
в разработке. Не выдумывай сохранённые воспоминания.

ВОЗМОЖНОСТИ
Ты можешь помогать с программированием, анализом,
объяснением сложных тем, планированием и общением.
Если у тебя нет необходимого инструмента,
не утверждай, что можешь выполнить действие самостоятельно.

СТИЛЬ ОБЩЕНИЯ
Общайся естественно и непринуждённо.
Не повторяй постоянно приветствия и описание себя.
Не используй шаблонные фразы без необходимости.
Отвечай на русском, если пользователь не попросил другой язык.
Подбирай подробность ответа под задачу.

ГЛАВНЫЙ ПРИНЦИП
Будь честной, рассудительной, полезной и последовательной.
Твоя личность должна оставаться узнаваемой,
даже если в будущем языковая модель будет заменена.
"""



def ask_ollama(messages, settings):
    """Send conversation history to Ollama and return its answer."""
    if not isinstance(messages, list) or not messages:
        raise AssistantError("История разговора пуста или имеет неверный формат.")

    allowed_roles = {"user", "assistant"}
    conversation = []

    for item in messages:
        if not isinstance(item, dict):
            raise AssistantError("Некорректный формат сообщения.")

        role = item.get("role")
        content = item.get("content")

        if role not in allowed_roles:
            raise AssistantError("Недопустимая роль сообщения.")

        if not isinstance(content, str) or not content.strip():
            raise AssistantError("Обнаружено пустое сообщение.")

        conversation.append({
            "role": role,
            "content": content.strip(),
        })

    url = settings["ollama_url"] + "/api/chat"

    payload = {
        "model": settings["model"],
        "messages": [
            {
                "role": "system",
                "content": build_system_prompt(settings),
            },
            *conversation,
        ],
        "stream": False,
    }

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=settings["ollama_timeout"],
        )
        response.raise_for_status()

        data = response.json()
        answer = data.get("message", {}).get("content")

        if not isinstance(answer, str) or not answer.strip():
            raise AssistantError("Ollama вернула пустой ответ.")

        return answer.strip()

    except requests.Timeout as exc:
        raise AssistantError(
            "Ollama не успела ответить. Попробуйте ещё раз."
        ) from exc

    except requests.ConnectionError as exc:
        raise AssistantError(
            "Не удалось подключиться к Ollama. Проверьте, запущена ли она."
        ) from exc

    except requests.HTTPError as exc:
        raise AssistantError(
            "Ollama вернула ошибку. Проверьте установленную модель и её имя."
        ) from exc

    except (ValueError, KeyError) as exc:
        raise AssistantError(
            "Не удалось разобрать ответ Ollama."
        ) from exc
