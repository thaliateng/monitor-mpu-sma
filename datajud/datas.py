"""Funções de leitura reaproveitadas do teste_datajud.py (sem mudança de lógica)."""
import datetime as dt


def ler_data(texto):
    """A API usa às vezes ISO (2023-01-15T10:00:00Z) e às vezes 20230115100000."""
    if not texto:
        return None
    try:
        return dt.datetime.fromisoformat(texto.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        try:
            return dt.datetime.strptime(texto[:14], "%Y%m%d%H%M%S")
        except ValueError:
            return None


def complementos(movimento):
    """Nomes dos complementos de um movimento, corrigindo a codificação ("Ã³" -> "ó")."""
    nomes = []
    for c in movimento.get("complementosTabelados", []):
        t = c.get("nome") or c.get("descricao") or ""
        try:
            t = t.encode("latin1").decode("utf8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
        nomes.append(t)
    return nomes
