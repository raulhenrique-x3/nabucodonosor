"""Autenticação única na API oficial do Mercado Livre (OAuth).

Pré-requisitos (5 min):
  1. Crie um aplicativo gratuito em https://developers.mercadolibre.com.br
  2. Em "Callback URL de redirecionamento", cadstre exatamente:
     https://example.com/callback  (ou defina MELI_REDIRECT_URI no .env)
  3. Coloque MELI_CLIENT_ID e MELI_CLIENT_SECRET no .env

Depois rode: python scripts/meli_auth.py
Abra a URL impressa, autorize com sua conta ML e cole o código da URL
de retorno. O refresh_token fica salvo no banco e é renovado sozinho.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from nabu import config, storage  # noqa: E402


def main() -> None:
    if not (config.MELI_CLIENT_ID and config.MELI_CLIENT_SECRET):
        print("Defina MELI_CLIENT_ID e MELI_CLIENT_SECRET no .env primeiro.")
        print("Crie o app em https://developers.mercadolibre.com.br")
        sys.exit(1)
    import requests
    auth_url = (
        "https://auth.mercadolibre.com.br/authorization"
        f"?response_type=code&client_id={config.MELI_CLIENT_ID}"
        f"&redirect_uri={config.MELI_REDIRECT_URI}"
    )
    print("1. Abra esta URL, faça login e autorize o aplicativo:\n")
    print("   " + auth_url + "\n")
    code = input("2. Cole o valor de 'code=' da URL de retorno: ").strip()
    r = requests.post(
        "https://api.mercadolibre.com/oauth/token",
        data={"grant_type": "authorization_code", "code": code,
              "client_id": config.MELI_CLIENT_ID,
              "client_secret": config.MELI_CLIENT_SECRET,
              "redirect_uri": config.MELI_REDIRECT_URI},
        timeout=30)
    data = r.json() if r.status_code == 200 else {}
    if not data.get("access_token"):
        print("Falhou:", data.get("message", r.status_code))
        sys.exit(1)
    storage.init()
    storage.set_state("meli_access_token", data["access_token"])
    storage.set_state("meli_refresh_token", data.get("refresh_token", ""))
    print("Autenticado! O Nabucodonosor agora consulta pela API oficial do ML.")
    print("(O access_token é renovado automaticamente a cada ~6 h. Para revogar,"
          " apague a aplicação em developers.mercadolibre.com.br.)")


if __name__ == "__main__":
    main()
