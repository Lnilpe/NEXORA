"""NEXORA application entry point."""
import os

from nexora.config import load_settings
from nexora.logging_setup import configure_logging
from nexora.security import load_access_token
from nexora.web import create_app


def main() -> None:
    settings = load_settings()
    logger = configure_logging(settings["log_file"])
    token, created = load_access_token(settings["token_file"])

    if os.getenv("NEXORA_ACCESS_TOKEN"):
        print("\nИспользуется код доступа из переменной окружения NEXORA_ACCESS_TOKEN.")
    elif created:
        print("\nПервый запуск NEXORA.")
        print("Сохраните код доступа — он больше не будет генерироваться заново:")
        print(token)
    else:
        print(f"Код доступа сохранён в файле: {settings['token_file']}")

    app = create_app(settings=settings, access_token=token, logger=logger)
    print(f"\nNEXORA запущена: http://{settings['host']}:{settings['port']}")
    print("Сервер доступен только на этом компьютере. Для остановки нажмите Ctrl+C.\n")
    app.run(
        host=settings["host"],
        port=settings["port"],
        debug=False,
        use_reloader=False,
    )


if __name__ == "__main__":
    main()
