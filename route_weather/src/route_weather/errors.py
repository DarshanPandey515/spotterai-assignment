class RouteWeatherError(Exception):
    def __init__(self, code: str, message: str, fields: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.fields = fields or {}


class InvalidInput(RouteWeatherError, ValueError):
    pass


class ProviderFailure(RouteWeatherError):
    pass


class RequestTimeout(RouteWeatherError):
    pass
