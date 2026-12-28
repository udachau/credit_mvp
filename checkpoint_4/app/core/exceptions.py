from enum import Enum


class ErrorKind(Enum):
    AUTHENTICATION_REQUIRED = (401, "Требуется Bearer-токен")
    INVALID_CREDENTIALS = (401, "Неверные учётные данные")
    INVALID_TOKEN = (401, "Недействительный токен")
    TOKEN_EXPIRED = (401, "Срок действия токена истёк")
    PERMISSION_DENIED = (403, "Недостаточно прав")
    INVALID_FILTERS = (400, "Противоречивые границы фильтра")
    PREDICTION_NOT_FOUND = (404, "Предсказание не найдено")
    PREDICTION_ERROR = (500, "Не удалось выполнить предсказание")
    INTERNAL_ERROR = (500, "Внутренняя ошибка сервиса")
    DATABASE_UNAVAILABLE = (503, "База данных недоступна")
    MODEL_UNAVAILABLE = (503, "Модель недоступна")


class AppError(Exception):
    def __init__(self, kind: ErrorKind):
        super().__init__(kind.name)
        self.kind = kind
