import httpx

from app.config import settings

REST_ENDPOINT = "/webservice/rest/server.php"


class MoodleError(Exception):
    def __init__(self, message: str, errorcode: str | None = None):
        super().__init__(message)
        self.errorcode = errorcode


async def call_moodle_function(wsfunction: str, **params) -> dict | list:
    """Chama a wsfunction indicada no Moodle e devolve o JSON de resposta."""
    query = {
        "wstoken": settings.moodle_token,
        "wsfunction": wsfunction,
        "moodlewsrestformat": "json",
        **params,
    }

        # O texto dos erros do httpx inclui a URL da requisição (com o wstoken),
        # então a mensagem é montada sem reaproveitar o texto original.
    try:
        async with httpx.AsyncClient(base_url=settings.moodle_base_url, timeout=10) as client:
            response = await client.get(REST_ENDPOINT, params=query)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPStatusError as exc:
        raise MoodleError(f"Moodle respondeu HTTP {exc.response.status_code}") from None
    except httpx.HTTPError as exc:
        raise MoodleError(f"Falha ao comunicar com o Moodle ({type(exc).__name__})") from None
    except ValueError:
        raise MoodleError("Resposta do Moodle não é um JSON válido") from None

        # O Moodle responde HTTP 200 mesmo em erro, com "exception", "errorcode" e "message".
    if isinstance(data, dict) and "exception" in data:
        raise MoodleError(data.get("message", "Erro do Moodle"), data.get("errorcode"))

    return data