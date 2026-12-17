"""Validação de entradas. Também barra senhas digitadas por engano."""
import re
from urllib.parse import parse_qsl, urlsplit, urlunsplit


class ValidationError(ValueError):
    pass


SECRET_PARAMS = {"senha", "password", "passwd", "pwd", "token", "access_token", "apikey", "api_key"}
SECRET_TEXT = re.compile(r"\b(senha|password|pwd)\b\s*[:=]\s*\S", re.IGNORECASE)


def clean_name(value: str, what: str = "nome") -> str:
    value = " ".join(value.split())
    if not value:
        raise ValidationError(f"Informe o {what}.")
    if len(value) > 80:
        raise ValidationError(f"O {what} deve ter no máximo 80 caracteres.")
    return value


def clean_url(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValidationError("Há um link vazio.")
    if "://" not in value:
        value = "https://" + value
    if any(c.isspace() for c in value):
        raise ValidationError(f"O link não pode conter espaços: {value}")
    try:
        parts = urlsplit(value)
        parts.port  # levanta ValueError se a porta for inválida
    except ValueError:
        raise ValidationError(f"Link inválido: {value}") from None
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise ValidationError(f"Use um endereço http ou https válido: {value}")
    if parts.username or parts.password:
        raise ValidationError("Não coloque usuário ou senha dentro do link.")
    if any(key.lower() in SECRET_PARAMS for key, _ in parse_qsl(parts.query)):
        raise ValidationError("O link contém senha ou token. Use o endereço da tela de login.")
    return value


def clean_text(value: str, what: str) -> str:
    value = value.strip()
    if SECRET_TEXT.search(value):
        raise ValidationError(f"O campo '{what}' parece conter uma senha. Guarde-a no navegador ou em um cofre de senhas.")
    return value


def clean_profile(value: str) -> str:
    value = value.strip()
    if value and not re.fullmatch(r"[\w .-]{1,60}", value):
        raise ValidationError("Perfil do Chrome inválido. Exemplos: Default, Profile 1.")
    return value


def url_key(url: str) -> str:
    """Chave para detectar links duplicados sem alterar o link que será aberto."""
    p = urlsplit(url)
    host = p.hostname or ""
    default_port = {"http": 80, "https": 443}.get(p.scheme.lower())
    if p.port and p.port != default_port:
        host += f":{p.port}"
    path = p.path.rstrip("/")
    return urlunsplit((p.scheme.lower(), host, path, p.query, p.fragment))
