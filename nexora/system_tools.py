"""Small, explicitly allowed local system tools."""
import platform
import subprocess

import psutil


def get_system_status():
    memory = psutil.virtual_memory()
    return (
        f"ОС: {platform.system()} {platform.release()}\n"
        f"Процессор: {psutil.cpu_percent(interval=0.2)}%\n"
        f"Оперативная память: {memory.percent}% занято "
        f"({memory.used // (1024 ** 3)} ГБ из {memory.total // (1024 ** 3)} ГБ)"
    )


def launch_calculator():
    if platform.system() != "Windows":
        raise RuntimeError("Калькулятор доступен только на Windows.")
    subprocess.Popen(["calc.exe"], shell=False)
    return "Калькулятор запущен."
